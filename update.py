import sys
# 导入requests库，用于发送网络请求
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import threading
# 导入hashlib库，用于进行md5加密
import hashlib
# 导入zlib库，用于进行zlib解压缩
import zlib
# 导入os库，用于进行文件和目录操作
import os
import shutil
import time
import json
import re
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from PIL import Image
import slpp

import logging

# 配置日志：同时输出到文件和控制台
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("update_log.txt", encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

qww = lambda x, y: True if x == y else False

# 定义一个常数，表示图片的前缀
IMAGE_PREFIX = "https://dugrqaqinbtcq.cloudfront.net/product/ynnFQcGDLfaUcGhp/assets/ultra/images/hscene_r18/"
# 定义一个常数，表示语音的前缀
VOICE_PREFIX = "https://dugrqaqinbtcq.cloudfront.net/product/ynnFQcGDLfaUcGhp/assets/voice/c/"
# 定义一个常数，表示剧本的前缀
SCRIPT_PREFIX = "https://dugrqaqinbtcq.cloudfront.net/product/ynnFQcGDLfaUcGhp/assets/event/hscene_r18/"
#定义一个常数，表示spine动画文件的前缀
URL_R18 = 'https://dugrqaqinbtcq.cloudfront.net/product/ynnFQcGDLfaUcGhp/assets/hscene_r18_spine/'
# scene folder
SCENE_PATH = "scenes"

def main():
    try:
        logger.info("Flower knight girl Viewer更新程序开始运行...")
        # 将时间间隔转换为天数
        YOUR_TIME_INTERVAL = 30  # 30天

        # 将时间间隔转换为秒
        time_interval_in_seconds = YOUR_TIME_INTERVAL * 24 * 60 * 60

        #检查文件是否存在
        if os.path.isfile("differenceList.txt"):
            # 如果文件存在，则获取文件的修改时间
            file_time = os.path.getmtime("differenceList.txt")
            # 获取当前时间
            current_time = time.time()
            # 计算文件的年龄（以秒为单位）
            file_age = current_time - file_time
            # 如果文件的年龄超过指定时间，则重新获取数据
            if file_age > time_interval_in_seconds:
                logger.info("differenceList.txt 已过期，尝试重新获取...")
                datalist = get_difference_list()
                if not datalist:
                    return
                # 将数据保存到文本文件中
                with open("differenceList.txt", "w") as f:
                    for item in datalist:
                        f.write(str(item) + "\n")
            else:
                logger.info("从本地加载 differenceList.txt")
                # 如果文件未过期，则读取文件并将其转换为整数列表
                with open("differenceList.txt", "r") as f:
                    datalist = [int(line.strip()) for line in f.readlines()]
        else:
            logger.info("未找到 differenceList.txt，开始从 Wiki 获取数据...")
            # 如果文件不存在，则重新获取
            datalist = get_difference_list()
            if not datalist:
                return
            # 将数据保存到文本文件中
            with open("differenceList.txt", "w") as f:
                for item in datalist:
                    f.write(str(item) + "\n")

        # datalist = [100011]
        if not datalist:
            logger.warning("未发现需要更新的角色数据。")
        else:
            logger.info(f"发现 {len(datalist)} 个新角色需要下载。")
            sub(datalist)

        # 更新完成后，自动生成或更新 meta.js
        logger.info("开始生成/更新搜索索引 (meta.js)...")
        update_meta_if_needed(time_interval_in_seconds)

        logger.info("所有操作已完成！")
        input("按下Enter键退出...")

    except Exception as e:
        logger.error(f"程序运行发生致命错误: {str(e)}", exc_info=True)
        input("程序异常退出，请检查 update_log.txt 后按回车键结束...")

def sub(datalist):
    if not os.path.exists(SCENE_PATH):
        os.mkdir(SCENE_PATH)

    # 创建线程池
    executor = ThreadPoolExecutor(max_workers=10)  # 设置线程池的最大线程数

    # 提交任务到线程池
    results = []
    for id in datalist:
        future = executor.submit(download_role, id)
        results.append(future)

    # 等待所有任务完成
    for future in results:
        future.result()

    # 关闭线程池
    executor.shutdown()

    #获取sceneData.js
    get_sceneData()

def download_role(id):
    # 已知无场景的联动角色ID（转生史莱姆）
    exclude_list = [131807,134207,140829,154801]
    for i in exclude_list:
        if (id == i or id == i+2):
            return
    logger.info(f"线程启动：角色 ID {id}")

    # 定义一个变量，表示角色的形态，1表示普通形态，2表示开花形态
    form = 1
    if id > 400000:
        form = 2
        id -= 300000
    # 定义一个变量，表示资源文件夹的名称
    folder_name = "c" + str(id)
    # 如果形态为2，表示开花形态，需要在资源文件夹的名称后面加上_2
    if form == 2:
        folder_name += "_2"
    #
    folder_path = SCENE_PATH+"/"+folder_name
    # 创建资源文件夹
    if not os.path.exists(folder_path):
        os.mkdir(folder_path)
    # 在资源文件夹中创建images文件夹
    if not os.path.exists(folder_path + "/images"):
        os.mkdir(folder_path + "/images")
    # 在资源文件夹中创建voices文件夹
    if not os.path.exists(folder_path + "/voices"):
        os.mkdir(folder_path + "/voices")

    # 定义一个变量，表示图片的数量，根据您的需求可以修改
    image_num = 2
    # 遍历图片的数量，从0开始计数
    None_H = False
    for i in range(image_num):
        # 定义一个变量，表示图片的名称，根据您的需求可以修改
        if form == 1:
            image_name = "r18_" + str(id) + "_00" + str(i)
        elif form == 2:
            image_name = "r18_" + str(id) + "_10" + str(i)
        # 使用md5加密图片的名称，并转换为16进制字符串
        image_md5 = hashlib.md5(image_name.encode()).hexdigest()
        # 拼接图片的url，使用前缀和加密后的字符串，并添加.bin后缀
        image_url = IMAGE_PREFIX + image_md5 + ".bin"
        # 拼接图片的文件名，使用资源文件夹名称和图片名称，并添加.jpg后缀
        image_file_name = folder_path + "/images/" + image_name + ".jpg"
        # 调用函数，下载图片，并保存为jpg格式
        None_H = download_image(image_url, image_file_name, folder_path + "/images", image_num)
    if None_H == True:
        # 删除文件夹及其内容
        shutil.rmtree(folder_path)
        print(folder_path + "该角色无场景")
        return

    # 定义一个变量，表示剧本的名称，根据您的需求可以修改
    if form == 1:
        script_name = "hscene_r18_" + str(id)
    elif form == 2:
        script_name = "hscene_r18_" + str(id) + "_2"
    # 使用md5加密剧本的名称，并转换为16进制字符串
    script_md5 = hashlib.md5(script_name.encode()).hexdigest()
    # 拼接剧本的url，使用前缀和加密后的字符串，并添加.bin后缀
    script_url = SCRIPT_PREFIX + script_md5 + ".bin"
    # 拼接剧本的文件名，使用资源文件夹名称和script.txt作为名称，并添加.txt后缀
    # script_file_name = folder_name + "/script.txt"
    # 调用函数，下载剧本，并保存为txt格式，并进行zlib解压缩
    download_script(script_url, folder_path + "/script_original.txt")

    result = script_conversion(folder_path, folder_path + "/script_original.txt")
    is_spine = result[0]
    voice_num = result[1]
    voice_list = result[2]
    if is_spine == True:
        download_spine(str(id), folder_path, URL_R18)

    print("音频数量" + str(voice_num))
    voiceComplete = True;
    if voice_num != 0:
        # 遍历解析剧本得到的音频名称
        for voice_name in voice_list:
            # 使用md5加密语音的名称，并转换为16进制字符串
            voice_md5 = hashlib.md5(voice_name.encode()).hexdigest()
            # 拼接语音的url，使用前缀和角色id和加密后的字符串，并添加.mp3后缀
            voice_url = VOICE_PREFIX + str(id) + "/" + voice_md5 + ".mp3"
            # 拼接语音的文件名，使用资源文件夹名称和语音名称，并添加.mp3后缀
            voice_file_name = folder_path + "/voices/" + voice_name + ".mp3"
            if os.path.exists(folder_path + "/voices/" + voice_name + ".mp3"):
                print(voice_name + ".mp3"+"已存在!")
                continue
            # 调用函数，下载语音，并保存为mp3格式
            print(voice_name)
            voiceComplete = download_voice(voice_url, voice_file_name)

    # 打印完成信息
    if voiceComplete == False:
        logger.info(f"角色 ID {id} 资源文件夹已经生成完毕，请查看")
    return

# 定义一个函数，用于从数据结构中提取角色的id
def get_id_from_data():
    # folder_path = "E:\さいきん\Flower\kfg-viewer\public\scenes"
    folder_path = SCENE_PATH
    folder_names = []

    if os.path.exists(folder_path):
        for folder_name in os.listdir(folder_path):
            if folder_name.startswith("c"):
                if "_" in folder_name:
                    # If the folder name is c110001_2, then we need to add 300000 to 110001 to get 410001
                    folder_id = int(folder_name[1:7]) + 300000
                else:
                    # If the folder name is c100001, then we need to remove the first character to get 100001
                    folder_id = int(folder_name[1:])
                folder_names.append(folder_id)

    return folder_names


# 定义一个函数，用于判断一个id是否在数据结构中
def in_data(id, data_id_list):
    # 判断id是否在数据结构的id列表中
    if id in data_id_list:
        # 如果在列表中，返回True
        return True
    else:
        # 如果不在列表中，返回False
        return False


def get_difference_list():
    # 获取data.json中的数据
    lua_table = get_lua_table(None)
    if lua_table is None:
        logger.error("无法获取 Wiki 数据，程序终止")
        return []
    data_list = filter_fields(lua_table)

    # 获取本地文件夹中的数据
    local_id_list = get_id_from_data()

    # 输出data_list的所有id
    data_id_list = [data['id'] for data in data_list]
    print("Data ID List:", data_id_list)

    # 输出local_id_list的所有id
    print("Local ID List:", local_id_list)

    # 找出ID差集，并保存
    differenceSet = set(data_id_list).difference(set(local_id_list))
    differenceList = list(differenceSet)
    print("Difference List:", differenceList)
    if differenceList:
        with open("differenceList.txt", "w") as f:
            for differenceID in differenceList:
                f.write(str(differenceID) + "\n")

    return differenceList

def get_lua_table(url):
    # 使用 MediaWiki API 接口直接获取页面源码，避免 Cloudflare 人机验证
    api_url = "https://flowerknight.fandom.com/api.php"
    params = {
        "action": "query",
        "format": "json",
        "titles": "Module:MasterCharacterData",
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main"
    }
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    logger.info(f"正在通过 API 请求数据: {api_url}")
    
    try:
        response = requests.get(api_url, params=params, headers=headers, timeout=15)
        logger.info(f"HTTP 响应状态码: {response.status_code}")
        
        if response.status_code != 200:
            logger.error("API 请求失败，可能依然被拦截")
            return None
        
        data = response.json()
        pages = data.get("query", {}).get("pages", {})
        
        # 获取第一个页面的 page_id
        page_id = list(pages.keys())[0]
        if page_id == "-1":
            logger.error("未找到页面数据，请检查 titles 拼写")
            return None
        
        # 提取真正的页面源码内容
        raw_lua_text = pages[page_id]["revisions"][0]["slots"]["main"]["*"]
        logger.info(f"成功获取原始 Lua 文本！长度: {len(raw_lua_text)} 字符")
        
        # 解析 Lua 数据
        lua_table_str = raw_lua_text.split('return ')[1]
        lua_table = slpp.SLPP().decode(lua_table_str)
        logger.info(f"成功使用 slpp 解析，共获取到 {len(lua_table)} 条角色数据")
        
        return lua_table
        
    except requests.exceptions.RequestException as e:
        logger.error(f"网络异常: {e}")
        return None
    except Exception as e:
        logger.error(f"解析 Lua 数据失败: {e}")
        return None

def filter_fields(lua_table):
    chara_data = []
    for key, value in lua_table.items():
        chara = {
            'id': value.get('id'),
            'name': value.get('name'),
            'reading': value.get('reading'),
            'rarity': value.get('rarity'),
            'tier3PowersOnlyBloom': value.get('tier3PowersOnlyBloom')
        }
        if chara['id'] < 700001:
            chara_data.append(chara)
        if chara['tier3PowersOnlyBloom'] == 0 and chara['id'] < 700001:
            charaBloomed = {
                'id': value.get('id') + 300000,
                'name': value.get('name'),
                'reading': value.get('reading'),
                'rarity': value.get('rarity'),
                'tier3PowersOnlyBloom': value.get('tier3PowersOnlyBloom')
            }
            chara_data.append(charaBloomed)
    return chara_data

#遍历scenes文件夹并输出sceneData.js
def get_sceneData():
    scenes_dir = SCENE_PATH
    scene_data = {}
    scene_data_name = "sceneData"

    # 遍历scenes文件夹
    count = 0
    for scene_folder in os.listdir(scenes_dir):
        scene_id = scene_folder[1:7]

        if "_" in scene_folder:
            form = 2
        else:
            form = 1

        # 检查是否包含spines文件夹
        has_spines = os.path.exists(os.path.join(scenes_dir, scene_folder, 'spines'))


        scene_data[scene_folder] = {
            "SCRIPTS": {
                "PART1": {
                    "SCRIPT": open(os.path.join(scenes_dir, scene_folder, 'script.txt'), encoding='utf-8').read().split(
                        '\n'),
                    "HIERARCHY": {
                        "pairList": []
                    },
                    "NAME": scene_folder,
                    "THUMBNAIL": f"r18_{scene_id}_000" if form == 1 else f"r18_{scene_id}_100",
                    "ANIMATED": "1" if has_spines else "0"
                }
            }
        }

        count += 1

    logger.info(f"正在生成 sceneData.js，共计处理 {count} 个场景文件夹")

    output_path = os.path.join('data', 'scripts', 'data')
    if not os.path.exists(output_path):
        os.makedirs(output_path)
        logger.info(f"创建输出目录: {output_path}")

    # 输出sceneData.js
    scene_data_js = f"{scene_data_name} = {json.dumps(scene_data, indent=2, ensure_ascii=False)}"
    output_file = os.path.join(output_path, f'{scene_data_name}.js')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(scene_data_js)
    logger.info(f"sceneData.js 已成功保存到 {output_file}")

# 定义一个函数，用于下载图片，并保存为jpg格式
def download_image(url, file_name, image_path, image_num):

    # 获取路径下的文件数量
    file_count = len(os.listdir(image_path))

    # 判断文件数量是否与 image_num 相同
    if file_count == image_num:
        # 文件数量与 image_num 相同，说明文件已存在，直接返回，不进行下载
        return

    max_retries = 5

    for i in range(max_retries):

        try:
            # 定义重试策略
            retry_strategy = Retry(
                total=50,  # 最大重试次数
                status_forcelist=[500, 502, 503, 504],  # 遇到这些状态码时重试
                backoff_factor=1  # 重试之间的时间间隔
            )

            # 创建一个会话对象
            session = requests.Session()
            session.mount("http://", HTTPAdapter(max_retries=retry_strategy))
            session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

            # 发送网络请求，获取图片的内容
            response = session.get(url)
            # 判断网络请求是否成功
            if response.status_code == 200:
                # 获取图片的二进制数据
                image_data = response.content
                # 打开一个文件，以二进制写入模式
                with open(file_name, "wb") as f:
                    # 将图片的二进制数据写入文件中
                    f.write(image_data)
                    # 关闭文件
                    f.close()
                    return
            else:
                # 打印错误信息
                print(file_name+"-网络请求失败，请检查url是否正确:"+url+"\n", file=sys.stderr)
                None_H = True
                return None_H

        except Exception as e:
            print(f"Download exception: {e}")

            if i == max_retries - 1:
                print(f"Failed after {max_retries} retries for {url}")
                return

            else:
                time.sleep(1)
                continue


# 定义一个函数，用于下载语音，并保存为mp3格式
def download_voice(url, file_name):

    max_retries = 5

    for i in range(max_retries):

        try:
            # 定义重试策略
            retry_strategy = Retry(
                total=50,  # 最大重试次数
                status_forcelist=[500, 502, 503, 504],  # 遇到这些状态码时重试
                backoff_factor=1  # 重试之间的时间间隔
            )

            # 创建一个会话对象
            session = requests.Session()
            session.mount("http://", HTTPAdapter(max_retries=retry_strategy))
            session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

            # 发送网络请求，获取语音的内容
            response = session.get(url)
            # 判断网络请求是否成功
            if response.status_code == 200:
                # 获取语音的二进制数据
                voice_data = response.content
                # 打开一个文件，以二进制写入模式
                with open(file_name, "wb") as f:
                    # 将语音的二进制数据写入文件中
                    f.write(voice_data)
                    # 关闭文件
                    f.close()
                    return False;
            else:
                # 打印错误信息
                print(file_name+"-网络请求失败，请检查url是否正确:"+url, file=sys.stderr)

        except Exception as e:
            print(f"Download exception: {e}")

            if i == max_retries - 1:
                print(f"Failed after {max_retries} retries for {url}")
                return

            else:
                time.sleep(1)
                continue


# 定义一个函数，用于下载剧本，并保存为txt格式，并进行zlib解压缩
def download_script(url, file_name):

    if os.path.exists(file_name):
        print(file_name+"已存在!\n")
        return

    max_retries = 5

    for i in range(max_retries):

        try:
            # 定义重试策略
            retry_strategy = Retry(
                total=50,  # 最大重试次数
                status_forcelist=[500, 502, 503, 504],  # 遇到这些状态码时重试
                backoff_factor=1  # 重试之间的时间间隔
            )

            # 创建一个会话对象
            session = requests.Session()
            session.mount("http://", HTTPAdapter(max_retries=retry_strategy))
            session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

            # 发送网络请求，获取剧本的内容
            response = session.get(url)
            # 判断网络请求是否成功
            if response.status_code == 200:
                try:
                    # 获取剧本的二进制数据，并进行zlib解压缩
                    script_data = zlib.decompress(response.content,wbits=15+32)
                    # 打开一个文件，以二进制写入模式
                    with open(file_name, "wb") as f:
                        # 将剧本的文本数据写入文件中
                        f.write(script_data)
                        # 关闭文件
                        f.close()
                        return
                except zlib.error:
                    logger.error(f"解压缩失败，文件可能损坏: {url}")
            else:
                # 打印错误信息
                logger.warning(f"下载失败 (HTTP {response.status_code}): {url}")

        except Exception as e:
            print(f"Download exception: {e}")

            if i == max_retries - 1:
                print(f"Failed after {max_retries} retries for {url}")
                return

            else:
                time.sleep(1)
                continue

def script_conversion(folder_path, script_original):


    if os.path.exists(folder_path+'/script.txt'):
        print(folder_path+'/script.txt'+"已存在!")
        # return None

    # 判断是否有动画
    is_spine = False
    voice_num = 0
    voice_list = []
    # 打开原始文件
    with open(script_original, 'r', encoding='utf-8') as f:
        # 读取所有行
        lines = f.readlines()
        # 创建一个空列表，用于存储转换后的行
        new_lines = []
        # 在列表中添加第一行固定内容
        new_lines.append('<BGM_PLAY>fkg_bgm_hscene001,1000\n')
        # 遍历原始文件的每一行
        for line in lines:
            if line == '':
                continue
            # 去掉行尾的换行符
            line = line.strip()
            # 去掉可能存在的 BOM 字符
            line = line.replace('\ufeff', '')
            # 如果行以 mess 开头，表示是对话内容
            if line.startswith('mess,'):
                # 用逗号分割行，得到四个部分
                parts = line.split(',')
                # 如果第二个部分为空，表示是内心对白
                if parts[1] == '':
                    # 在列表中添加<NAME_PLATE>标签和对白内容
                    new_lines.append('<NAME_PLATE>\n')
                    new_lines.append(parts[2] + '\n')
                    # 在列表中添加<PAUSE>标签
                    new_lines.append('<PAUSE>\n')
                # 如果第二个部分不为空，表示是人物对白
                else:
                    # 如果第四个部分不为空，表示有音频名称
                    if parts[3] != '':
                        voice_num += 1
                        # 拿音频名称
                        voice_list.append(parts[3].split('/')[1])
                        # 在列表中添加<VOICE_PLAY>标签和音频名称，其中音频名称需要去掉 ID，只保留 fkg_ 开头的部分
                        new_lines.append('<VOICE_PLAY>' + parts[3].split('/')[1] + '\n')
                    # 在列表中添加<NAME_PLATE>标签和人物名字
                    new_lines.append('<NAME_PLATE>' + parts[1] + '\n')
                    # 在列表中添加对白内容
                    new_lines.append(parts[2] + '\n')
                    # 在列表中添加<PAUSE>标签
                    new_lines.append('<PAUSE>\n')
            # 如果行以 effect 开头，表示是特效内容
            elif line.startswith('effect'):
                # 用逗号分割行，得到四个部分
                parts = line.split(',')
                # 如果第二个部分是 3，表示是白色淡入效果
                if parts[1] == '3':
                    # 在列表中添加<FADE_IN>标签和参数
                    new_lines.append('<FADE_IN>white,670\n')
                # 如果第二个部分是 4，表示是闪烁效果的结束
                elif parts[1] == '4':
                    # 在列表中添加闪烁效果的最后一个标签和参数
                    new_lines.append('<FADE_OUT>white,670\n')
                    # 如果第二个部分是 5，表示是闪烁效果的开始
                elif parts[1] == '5':
                    # 在列表中添加闪烁效果的一系列标签和参数
                    new_lines.append('<FADE_OUT>white,100\n')
                    new_lines.append('<FADE_IN>white,100\n')
                    new_lines.append('<WAIT>100\n')
                    new_lines.append('<FADE_OUT>white,200\n')
                    new_lines.append('<FADE_IN>white,200\n')
                    new_lines.append('<WAIT>100\n')
                    new_lines.append('<FADE_OUT>white,200\n')
                    new_lines.append('<FADE_IN>white,200\n')
                # 如果第二个部分是 6，表示是淡出效果
                if parts[1] == '6':
                    # 在列表中添加<FADE_OUT>标签和参数
                    new_lines.append('<FADE_OUT>black,670\n')
                # 如果第二个部分是 7，表示是淡入效果
                elif parts[1] == '7':
                    # 在列表中添加<FADE_IN>标签和参数
                    new_lines.append('<FADE_IN>black,670\n')
            # 如果行以 image 开头，表示是图片内容
            elif line.startswith('image,'):
                # 用逗号分割行，得到四个部分
                parts = line.split(',')
                # 在列表中添加<EV>标签和参数，其中图片名称需要去掉前缀 hscene_r18/
                new_lines.append('<EV>' + parts[1].replace('hscene_r18/', '') + ',NONE,0\n')
            # 如果行以 message_window 开头，表示是界面显示内容
            elif line.startswith('message_window,'):
                # 用逗号分割行，得到三个部分
                parts = line.split(',')
                # 如果第二个部分是 0，表示是隐藏界面
                if parts[1] == '0':
                    # 在列表中添加<UI_DISP>标签和参数
                    new_lines.append('<UI_DISP>OFF,0\n')
                # 如果第二个部分是 1，表示是显示界面
                elif parts[1] == '1':
                    # 在列表中添加<UI_DISP>标签和参数
                    new_lines.append('<UI_DISP>ON,0\n')
            # 如果行以 spine 开头，表示是动画内容
            elif line.startswith('spine,'):
                is_spine = True
                # 用逗号分割行，得到六个部分
                parts = line.split(',')
                # 在列表中添加<SPINE>标签和参数，其中动画名称需要去掉前缀 hscene_r18_spine/
                new_lines.append(
                    '<SPINE>' + parts[1].replace('hscene_r18_spine/', '') + ',' + ','.join(parts[2:]) + '\n')
            # 如果行以 spine_play 开头，表示是动画播放内容
            elif line.startswith('spine_play,'):
                # 用逗号分割行，得到四个部分
                parts = line.split(',')
                # 在列表中添加<SPINE_PLAY>标签和参数，去掉最后的逗号
                new_lines.append('<SPINE_PLAY>' + ','.join(parts[1:-1]) + '\n')
            # 如果行以 spine_effect 开头，表示是动画特效内容
            elif line.startswith('spine_effect,'):
                # 用逗号分割行，得到四个部分
                parts = line.split(',')
                # 只有当第三个部分为空时，才会执行对特效的处理
                if parts[2] == '':
                    # 如果第二个部分是 3，表示是白色淡入效果
                    if parts[1] == '3':
                        # 在列表中添加<FADE_IN2>标签和参数
                        new_lines.append('<FADE_IN2>white,670\n')
                    # 如果第二个部分是 4，表示是闪烁效果的结束
                    elif parts[1] == '4':
                        # 在列表中添加闪烁效果的最后一个标签和参数
                        new_lines.append('<FADE_OUT2>white,670\n')
                    # 如果第二个部分是 5，表示是闪烁效果的开始
                    elif parts[1] == '5':
                        # 在列表中添加闪烁效果的一系列标签和参数
                        new_lines.append('<FADE_OUT2>white,100\n')
                        new_lines.append('<FADE_IN2>white,100\n')
                        new_lines.append('<WAIT2>100\n')
                        new_lines.append('<FADE_OUT2>white,200\n')
                        new_lines.append('<FADE_IN2>white,200\n')
                        new_lines.append('<WAIT2>100\n')
                        new_lines.append('<FADE_OUT2>white,200\n')
                        new_lines.append('<FADE_IN2>white,200\n')
                    # 如果第二个部分是 6，表示是黑色淡出效果
                    elif parts[1] == '6':
                        # 在列表中添加<FADE_OUT2>标签和参数
                        new_lines.append('<FADE_OUT2>black,670\n')
                # 如果第二个部分是 7，表示是黑色淡入效果
                if parts[1] == '7':
                    # 在列表中添加<FADE_IN2>标签和参数
                    new_lines.append('<FADE_IN2>black,670\n')
            # 如果行以 spine_wait 开头，表示是动画等待内容
            elif line.startswith('spine_wait,'):
                # 用逗号分割行，得到三个部分
                parts = line.split(',')
                # 在列表中添加<WAIT2>标签和参数，其中等待时间需要乘以 1000 转换为毫秒
                new_lines.append('<WAIT2>' + str(int(float(parts[1]) * 1000)) + '\n')
        # 在列表末尾添加固定内容
        new_lines.append('<BGM_STOP>500\n')
        new_lines.append('<UI_DISP>OFF, 500\n')
        new_lines.append('<BG_OUT>500\n')
        new_lines.append('<SCENARIO_END>')
    # 打开新的文件，用于写入转换后的内容
    with open(folder_path+'/script.txt', 'w', encoding='utf-8') as f:
        # 遍历转换后的每一行
        for line in new_lines:
            # 写入文件，并在每一行后面加上换行符
            f.write(line)
    return is_spine,voice_num,voice_list

def download_spine(id, folder_name, url_r18):
    path_per_id = os.path.join(folder_name, "spines")
    os.makedirs(path_per_id, exist_ok=True)
    # atlas
    md5_name = hashlib.md5(('atlasr18_spine_' + id + '_000').encode()).hexdigest()
    res = requests.get(url_r18 + md5_name + '.bin')
    # print('atlasr18_spine_'+id+'_000')
    # print(url_r18+md5_name+'.bin')
    with open(os.path.join(path_per_id, 'atlasr18_spine_' + id + '_000.atlas'), 'wb') as fp:
        fp.write(zlib.decompress(res.content))

    md5_name = hashlib.md5(('spiner18_spine_' + id + '_000').encode()).hexdigest()
    res = requests.get(url_r18 + md5_name + '.bin')
    # p/rint(url_r18+md5_name+'.bin')
    with open(os.path.join(path_per_id, 'spiner18_spine_' + id + '_000.json'), 'wb') as fp:
        fp.write(zlib.decompress(res.content))

    # images loop
    for i in range(0, 7):
        if i == 0:
            webpname = 'webpr18_spine_' + id + '_000'
            webpsavename = 'r18_spine_' + id + '_000'
        else:
            webpname = 'webpr18_spine_' + id + '_000_' + str(i + 1)
            webpsavename = 'r18_spine_' + id + '_000_' + str(i + 1)

        md5_name = hashlib.md5((webpname).encode()).hexdigest()
        res = requests.get(url_r18 + md5_name + '.bin')
        if res.status_code == 200:
            # print(webpname)
            # print(url_r18+md5_name+'.bin')
            with open(os.path.join(path_per_id, webpsavename + '.png'), 'wb') as fp:
                fp.write(zlib.decompress(res.content))
            img = Image.open(os.path.join(path_per_id, webpsavename + '.png'))
            img.save(os.path.join(path_per_id, webpsavename + '.png'), 'png')
        else:
            print('not found for '+id+': ' + str(i + 1), file=sys.stderr)


# ==================== 搜索功能修复 (Meta.js 生成) ====================

def get_scene_ids_for_meta():
    """获取本地 scenes 文件夹中的所有场景ID"""
    scene_ids = []
    try:
        if not os.path.exists(SCENE_PATH):
            logger.warning(f"scenes 文件夹不存在: {SCENE_PATH}")
            return scene_ids
        
        folder_list = os.listdir(SCENE_PATH)
        logger.info(f"正在扫描 scenes 文件夹，共找到 {len(folder_list)} 个项目")
        
        for folder_name in folder_list:
            if folder_name.startswith("c"):
                try:
                    if "_" in folder_name:
                        folder_id = int(folder_name[1:7]) + 300000
                    else:
                        folder_id = int(folder_name[1:])
                    scene_ids.append(folder_id)
                except ValueError:
                    logger.debug(f"忽略无法识别的文件夹: {folder_name}")
                    continue
        
        logger.info(f"成功识别 {len(scene_ids)} 个场景ID")
    except Exception as e:
        logger.error(f"扫描 scenes 文件夹时发生异常: {e}")
    
    return scene_ids


def load_character_data():
    """从 data.json 加载角色数据"""
    data_path = 'data.json'
    try:
        if not os.path.exists(data_path):
            logger.warning(f"数据文件不存在: {data_path}")
            return []
        
        with open(data_path, 'r', encoding="utf-8") as f:
            data = json.load(f)
        
        chara_data = data.get('charaData', [])
        logger.info(f"成功加载 {len(chara_data)} 个角色数据")
        return chara_data
    except json.JSONDecodeError as e:
        logger.error(f"JSON 解析失败: {e}")
        return []
    except Exception as e:
        logger.error(f"加载数据文件时发生异常: {e}")
        return []


def get_aliases(name):
    """获取日文名称的别名（按空格分割）"""
    name = name.replace('(', ' ').replace(')', ' ')
    aliases = name.split()
    return aliases


def get_eng_aliases(eng_name):
    """获取英文名称的别名"""
    parts = eng_name.replace('(', '').replace(')', '').split()
    aliases = []
    
    for i in range(0, len(parts), 2):
        aliases.append(parts[i])
        if i + 1 < len(parts):
            aliases.append(parts[i + 1] + ' ' + parts[i])
            aliases.append(parts[i + 1])
    
    return aliases


def clean_wiki_text(text):
    """清理残留的 MediaWiki 链接标记，如 [[|名称]] 或 [[]]"""
    if not text:
        return ""
    text = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', str(text))
    return text.strip()


def get_eng_name(eng_name, char_id=None):
    """解析英文名称和形态，确保返回合法的 JS 标识符键名"""
    name = clean_wiki_text(eng_name)
    form = None

    if "(" in name:
        parts = name.split("(", 1)
        name = parts[0].strip()
        form_part = parts[1]
        if ")" in form_part:
            form_part = form_part.rsplit(")", 1)[0]
        form = form_part.strip().replace("-", "_") or None

    key = name.upper().replace(" ", "_").replace("-", "_").replace("'", "")
    key = re.sub(r'[^A-Z0-9_]', '_', key)
    key = re.sub(r'_+', '_', key).strip('_')

    if not key:
        base_id = (char_id - 300000) if (char_id is not None and char_id >= 300000) else char_id
        key = f"CHAR_{base_id}" if base_id is not None else "UNKNOWN"
    elif key[0].isdigit():
        key = f"CHAR_{key}"

    return key, form


def get_form_name(form):
    """获取形态名称"""
    if not form:
        return None
    
    parts = form.split()
    if len(parts) > 1:
        return parts[-1].lower()
    else:
        return form.lower()


def fetch_character_data_from_wiki():
    """从 Wiki 抓取角色数据并保存到 data.json"""
    api_url = "https://flowerknight.fandom.com/api.php"
    params = {
        "action": "parse",
        "format": "json",
        "page": "List_of_Flower_Knights_by_ID",
        "prop": "text"
    }
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    logger.info("正在从 Wiki 获取角色列表数据...")
    
    try:
        response = requests.get(api_url, params=params, headers=headers, timeout=15)
        
        if response.status_code != 200:
            logger.error("API 请求失败")
            return False
        
        data = response.json()
        html = data.get("parse", {}).get("text", {}).get("*", "")
        
        if not html:
            logger.error("无法获取页面内容")
            return False
        
        logger.info(f"成功获取页面内容，长度: {len(html)} 字符")
        
    except Exception as e:
        logger.error(f"获取 Wiki 数据失败: {e}")
        return False
    
    # 解析 HTML
    bs = BeautifulSoup(html, "html.parser")
    table = bs.find('table', class_='wikitable')
    if not table:
        logger.error("找不到角色数据表格")
        return False
    
    tbody = table.find('tbody')
    rows = tbody.find_all('tr')[2:] if tbody else table.find_all('tr')[2:]
    
    # 解析角色数据
    id_list = []
    for row in rows:
        cells = row.find_all('td')
        if len(cells) < 4:
            continue
        
        try:
            char_id = int(cells[1].get_text(strip=True))
            jap_link = cells[2].find('a')
            jap_name = clean_wiki_text(jap_link.get_text(strip=True) if jap_link else cells[2].get_text(strip=True))
            eng_link = cells[3].find('a')
            eng_name = clean_wiki_text(eng_link.get_text(strip=True) if eng_link else cells[3].get_text(strip=True))
            
            id_list.append({
                'id': char_id,
                'name': jap_name,
                'engName': eng_name
            })
        except (IndexError, ValueError) as e:
            logger.debug(f"解析角色数据行失败: {e}")
            continue
    
    logger.info(f"共抓取到 {len(id_list)} 个角色")
    
    # 只保存本地存在的角色
    scene_ids = get_scene_ids_for_meta()
    filtered_list = []
    for char in id_list:
        if char['id'] in scene_ids or (char['id'] + 300000) in scene_ids:
            filtered_list.append(char)
            # 如果开花形态存在，也添加
            if (char['id'] + 300000) in scene_ids:
                bloomed = char.copy()
                bloomed['id'] = char['id'] + 300000
                filtered_list.append(bloomed)
    
    logger.info(f"匹配到 {len(filtered_list)} 个本地场景")
    
    # 保存到 data.json
    try:
        data_obj = {"charaData": filtered_list}
        with open("data.json", 'w', encoding="utf-8") as fp:
            json.dump(data_obj, fp, indent=2, ensure_ascii=False)
        logger.info("成功保存 data.json")
        return True
    except Exception as e:
        logger.error(f"保存 data.json 失败: {e}")
        return False


def generate_meta():
    """生成 meta.js 文件"""
    logger.info("=" * 50)
    logger.info("开始生成 meta.js 文件")
    logger.info("=" * 50)
    
    scene_ids = get_scene_ids_for_meta()
    if not scene_ids:
        logger.error("没有找到任何场景ID，无法生成 meta.js")
        return False
    
    chara_data = load_character_data()
    if not chara_data:
        logger.error("没有加载到任何角色数据，无法生成 meta.js")
        return False
    
    artist_dict = {}
    tag_dict = {}
    cv_dict = {}
    char_dict = {}
    scene_dict = {}
    
    for chara in chara_data:
        char_id = chara['id']
        
        if char_id in scene_ids:
            name = clean_wiki_text(chara.get('name', ''))
            raw_eng_name = clean_wiki_text(chara.get('engName', ''))
            eng_name, form = get_eng_name(raw_eng_name, char_id=char_id)
            form_name = get_form_name(form)
            aliases = get_aliases(name)
            eng_alias = get_eng_aliases(raw_eng_name)
            
            if eng_name not in char_dict:
                char_dict[eng_name] = {"base": {}}
            
            if form:
                if "form" not in char_dict[eng_name]:
                    char_dict[eng_name]["form"] = {}
                char_dict[eng_name]["form"][form_name] = {
                    "name": {
                        "eng": raw_eng_name,
                        "engAlias": eng_alias,
                        "jap": name,
                        "japAlias": aliases,
                    }
                }
            else:
                char_dict[eng_name]["base"]["name"] = {
                    "eng": raw_eng_name,
                    "engAlias": eng_alias,
                    "jap": name,
                    "japAlias": aliases
                }
                char_dict[eng_name]["base"]["tags"] = []
                char_dict[eng_name]["base"]["gender"] = "female"
                char_dict[eng_name]["base"]["artist"] = "ARTIST.IGNORE"
                char_dict[eng_name]["base"]["cv"] = "CV.IGNORE"
            
            # 生成场景字典
            scene_id_str = str(char_id) if char_id < 300000 else f"{char_id - 300000}_2"
            scene_dict[f'c{scene_id_str}'] = {
                'character': [f"CHAR.{eng_name}"],
                'tags': {
                    "female": [],
                    "male": [],
                    "location": [],
                    "misc": []
                },
                'ignoredCharacterTags': []
            }
            if form_name:
                scene_dict[f'c{scene_id_str}']['form'] = [form_name]
    
    # 填充空的 base
    for char_name, char_info in char_dict.items():
        if not char_info["base"] and char_info.get("form"):
            base_key = list(char_info["form"].keys())[0]
            char_info["base"] = char_info["form"][base_key].copy()
            char_info["base"]["tags"] = []
            char_info["base"]["gender"] = "female"
            char_info["base"]["artist"] = "ARTIST.IGNORE"
            char_info["base"]["cv"] = "CV.IGNORE"
    
    # 添加默认的 IGNORE 项
    artist_dict["IGNORE"] = {"eng": "", "engAlias": [], "jap": "", "japAlias": []}
    tag_dict["IGNORE"] = {"name": "", "aliases": [], "parents": []}
    cv_dict["IGNORE"] = {"eng": "", "engAlias": [], "jap": "", "japAlias": []}
    
    # 写入文件
    try:
        output_path = os.path.join('data', 'scripts', 'data')
        if not os.path.exists(output_path):
            os.makedirs(output_path)
            logger.info(f"创建输出目录: {output_path}")
        
        output_file = os.path.join(output_path, 'meta.js')
        logger.info(f"正在写入文件: {output_file}")
        
        with open(output_file, 'w', encoding="utf-8") as f:
            meta = f"var ARTIST = {json.dumps(artist_dict, ensure_ascii=False, indent=2)}\n\n"
            meta += f"var CV = {json.dumps(cv_dict, ensure_ascii=False, indent=2)}\n\n"
            meta += f"var TAG = {json.dumps(tag_dict, ensure_ascii=False, indent=2)}\n\n"
            meta += f"var CHAR = {json.dumps(char_dict, ensure_ascii=False, indent=2)}\n\n"
            meta += f"var SCENE = {json.dumps(scene_dict, ensure_ascii=False, indent=2)}"
            
            # 替换引用为变量（仅匹配合法的 JS 标识符）
            meta = re.sub(r'"(ARTIST|CV|CHAR)\.([A-Za-z_][A-Za-z0-9_]*)"', r'\1.\2', meta)
            
            f.write(meta)
        
        logger.info("=" * 50)
        logger.info("meta.js 已成功生成！")
        logger.info(f"文件位置: {os.path.abspath(output_file)}")
        logger.info(f"包含 {len(char_dict)} 个角色，{len(scene_dict)} 个场景")
        logger.info("=" * 50)
        return True
    except Exception as e:
        logger.error(f"写入 meta.js 时发生异常: {e}")
        return False


def update_meta_if_needed(time_interval_in_seconds):
    """检查并更新 meta.js（如果需要）"""
    data_json_path = 'data.json'
    
    # 检查 data.json 是否需要更新
    if os.path.isfile(data_json_path):
        file_time = os.path.getmtime(data_json_path)
        current_time = time.time()
        file_age = current_time - file_time
        file_age_days = file_age / (24 * 60 * 60)
        logger.info(f"data.json 已存在，文件年龄: {file_age_days:.1f} 天")
        
        if file_age > time_interval_in_seconds:
            logger.info(f"data.json 超过 30 天，需要更新")
            fetch_character_data_from_wiki()
    else:
        logger.info("data.json 不存在，开始从网络获取数据")
        fetch_character_data_from_wiki()
    
    # 生成 meta.js
    generate_meta()


if __name__ == "__main__":
    main()