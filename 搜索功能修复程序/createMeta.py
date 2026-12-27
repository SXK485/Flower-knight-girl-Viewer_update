import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import json
import os
import random
import time
import urllib.request
import urllib.parse
import urllib.error
import re
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup

qww = lambda x, y: True if x == y else False
# import MeCab

# scenes_path = 'C:\\Users\\Du_gu\\Downloads\\Flower knight girl Viewer 1.3 (30-03-2025)\\package.nw\\scenes'
# 修改为相对当前目录的路径
scenes_path = os.path.join(os.getcwd(), 'scenes')
data_path = 'data.json'


def get_scene_ids():
    scene_ids = []
    try:
        if not os.path.exists(scenes_path):
            print(f"错误: scenes 文件夹不存在: {scenes_path}")
            return scene_ids
        
        folder_list = os.listdir(scenes_path)
        print(f"正在扫描 scenes 文件夹，共找到 {len(folder_list)} 个项目")
        
        for folder_name in folder_list:
            if folder_name.startswith("c"):
                try:
                    if "_" in folder_name:
                        folder_id = int(folder_name[1:7]) + 300000
                    else:
                        folder_id = int(folder_name[1:])
                    scene_ids.append(folder_id)
                except ValueError as e:
                    # 如果玩家建了 "c10_bak" 这种无法转成数字的文件夹，直接跳过不管
                    print(f"警告: 忽略无法识别的文件夹 {folder_name} (错误: {e})")
                    continue
                except Exception as e:
                    print(f"错误: 处理文件夹 {folder_name} 时发生异常: {type(e).__name__}: {e}")
                    continue
        
        print(f"成功识别 {len(scene_ids)} 个场景ID")
    except Exception as e:
        print(f"错误: 扫描 scenes 文件夹时发生异常: {type(e).__name__}: {e}")
    
    return scene_ids


def load_data():
    try:
        if not os.path.exists(data_path):
            print(f"错误: 数据文件不存在: {data_path}")
            return []
        
        with open(data_path, 'r', encoding="utf-8") as f:
            data = json.load(f)
        
        chara_data = data.get('charaData', [])
        print(f"成功加载 {len(chara_data)} 个角色数据")
        return chara_data
    except json.JSONDecodeError as e:
        print(f"错误: JSON 解析失败: {e}")
        return []
    except Exception as e:
        print(f"错误: 加载数据文件时发生异常: {type(e).__name__}: {e}")
        return []

def get_aliases(name):
    # mecab = MeCab.Tagger("-Owakati")

    # 删除括号
    name = name.replace('(', ' ').replace(')', ' ')

    # 按照空格分割字符串
    aliases = name.split()

    return aliases


def get_eng_aliases(eng_name):
    # 去除括号并分割字符串
    parts = eng_name.replace('(', '').replace(')', '').split()

    # 初始化结果列表
    aliases = []

    # 处理每一部分
    for i in range(0, len(parts), 2):
        # 添加第一个单词
        aliases.append(parts[i])
        # 如果存在第二个单词，将两个单词反过来并添加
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
    if not form:
        return None

    parts = form.split()
    if len(parts) > 1:
        return parts[-1].lower()
    else:
        return form.lower()


def generate_meta():
    print("=" * 50)
    print("开始生成 meta.js 文件")
    print("=" * 50)
    
    scene_ids = get_scene_ids()
    if not scene_ids:
        print("错误: 没有找到任何场景ID，无法生成 meta.js")
        return
    
    chara_data = load_data()
    if not chara_data:
        print("错误: 没有加载到任何角色数据，无法生成 meta.js")
        return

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

            formName = get_form_name(form)

            aliases = get_aliases(name)
            engAlias = get_eng_aliases(raw_eng_name)


            if eng_name not in char_dict:
                # char_dict[eng_name] = {}
                char_dict[eng_name] = {"base": {}}

            if form:
                if "form" not in char_dict[eng_name]:
                    char_dict[eng_name]["form"] = {}
                # char_dict[eng_name]["form"] = {"form": {}}
                char_dict[eng_name]["form"][formName] = {}
                char_dict[eng_name]["form"][formName]["name"] = {
                    "eng": raw_eng_name,
                    "engAlias": engAlias,
                    "jap": name,
                    "japAlias": aliases,
                }
                # char_dict[eng_name]["form"][formName]["tags"] = []
                # char_dict[eng_name]["form"][formName]["gender"] = "male"
                # char_dict[eng_name]["form"][formName]["artist"] = "ARTIST.IGNORE"
                # char_dict[eng_name]["form"][formName]["cv"] = "CV.IGNORE"
            else:
                char_dict[eng_name]["base"]["name"] = {
                    "eng": raw_eng_name,
                    "engAlias": engAlias,
                    "jap": name,
                    "japAlias": aliases
                }
                char_dict[eng_name]["base"]["tags"] = []
                char_dict[eng_name]["base"]["gender"] = "female"
                char_dict[eng_name]["base"]["artist"] = "ARTIST.IGNORE"
                char_dict[eng_name]["base"]["cv"] = "CV.IGNORE"

            # 检查 char_id 是否大于 300000，如果是，恢复原来的名称
            if char_id >= 300000:
                char_id -= 300000
                char_id = str(char_id)+"_2"
            scene_dict[f'c{char_id}'] = {
                'character': [f"CHAR.{eng_name}"]
                # 'nextScene': f'c{char_id}_2'
            }
            # 如果 formName 存在，添加 'form' 键值对
            if formName:
                scene_dict[f'c{char_id}']['form'] = [formName]

            scene_dict[f'c{char_id}']['tags'] = {
                "female": [],
                "male": [],
                "location": [],
                "misc": []
            }
            scene_dict[f'c{char_id}']['ignoredCharacterTags'] = []

    # 检查是否有空的char_dict[XXX]["base"]，如果有，用char_dict[XXX]["form"]赋值给它
    for char_name, char_info in char_dict.items():
        if not char_info["base"] and char_info.get("form"):
            base_key = list(char_info["form"].keys())[0]
            char_info["base"] = char_info["form"][base_key].copy()
            char_info["base"]["tags"] = []
            char_info["base"]["gender"] = "female"
            char_info["base"]["artist"] = "ARTIST.IGNORE"
            char_info["base"]["cv"] = "CV.IGNORE"

    artist_dict["IGNORE"] = {
        "eng": "",
        "engAlias": [],
        "jap": "",
        "japAlias": [],
    }

    tag_dict["IGNORE"] = {
        "name": "",
        "aliases": [],
        "parents": []
    }

    cv_dict["IGNORE"] = {
        "eng": "",
        "engAlias": [],
        "jap": "",
        "japAlias": [],
    }



    try:
        output_path = "data\scripts\data"
        if not os.path.exists(output_path):
            print(f"创建输出目录: {output_path}")
            os.makedirs(output_path)
        
        output = os.path.join(output_path, 'meta.js')
        print(f"正在写入文件: {output}")
        
        with open(output, 'w', encoding="utf-8") as f:
            meta = f"var ARTIST = {json.dumps(artist_dict, ensure_ascii=False, indent=2)}\n\nvar CV = {json.dumps(cv_dict, ensure_ascii=False, indent=2)}\n\n" \
                   f"var TAG = {json.dumps(tag_dict, ensure_ascii=False, indent=2)}\n\n" \
                   f"var CHAR = {json.dumps(char_dict, ensure_ascii=False, indent=2)}\n\nvar SCENE = {json.dumps(scene_dict, ensure_ascii=False, indent=2)}"
            meta = re.sub(r'"(ARTIST|CV|CHAR)\.([A-Za-z_][A-Za-z0-9_]*)"', r'\1.\2', meta)
            # meta = re.sub(r'"(.*?)":', r'\1:', meta)
            f.write(meta)
        
        print("=" * 50)
        print("meta.js 已成功生成！")
        print(f"文件位置: {os.path.abspath(output)}")
        print(f"包含 {len(char_dict)} 个角色，{len(scene_dict)} 个场景")
        print("=" * 50)
    except PermissionError as e:
        print(f"错误: 没有权限写入文件: {e}")
    except Exception as e:
        print(f"错误: 写入 meta.js 时发生异常: {type(e).__name__}: {e}")

def askURL(url):
    headers_list = [
        {
            'user-agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0.0; SM-G955U Build/R16NW) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.141 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 10; SM-G981B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/80.0.3987.162 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (iPad; CPU OS 13_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/87.0.4280.77 Mobile/15E148 Safari/604.1'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0; Pixel 2 Build/OPD3.170816.012) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/88.0.4324.109 Safari/537.36 CrKey/1.54.248666'
        }, {
            'user-agent': 'Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/88.0.4324.188 Safari/537.36 CrKey/1.54.250320'
        }, {
            'user-agent': 'Mozilla/5.0 (BB10; Touch) AppleWebKit/537.10+ (KHTML, like Gecko) Version/10.0.9.2372 Mobile Safari/537.10+'
        }, {
            'user-agent': 'Mozilla/5.0 (PlayBook; U; RIM Tablet OS 2.1.0; en-US) AppleWebKit/536.2+ (KHTML like Gecko) Version/7.2.1.0 Safari/536.2+'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; U; Android 4.3; en-us; SM-N900T Build/JSS15J) AppleWebKit/534.30 (KHTML, like Gecko) Version/4.0 Mobile Safari/534.30'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; U; Android 4.1; en-us; GT-N7100 Build/JRO03C) AppleWebKit/534.30 (KHTML, like Gecko) Version/4.0 Mobile Safari/534.30'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; U; Android 4.0; en-us; GT-I9300 Build/IMM76D) AppleWebKit/534.30 (KHTML, like Gecko) Version/4.0 Mobile Safari/534.30'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 7.0; SM-G950U Build/NRD90M) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/62.0.3202.84 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0.0; SM-G965U Build/R16NW) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/63.0.3239.111 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.1.0; SM-T837A) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/70.0.3538.80 Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; U; en-us; KFAPWI Build/JDQ39) AppleWebKit/535.19 (KHTML, like Gecko) Silk/3.13 Safari/535.19 Silk-Accelerated=true'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; U; Android 4.4.2; en-us; LGMS323 Build/KOT49I.MS32310c) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Windows Phone 10.0; Android 4.2.1; Microsoft; Lumia 550) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/46.0.2486.0 Mobile Safari/537.36 Edge/14.14263'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 6.0.1; Moto G (4)) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 6.0.1; Nexus 10 Build/MOB31T) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 4.4.2; Nexus 4 Build/KOT49H) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0.0; Nexus 5X Build/OPR4.170623.006) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 7.1.1; Nexus 6 Build/N6F26U) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0.0; Nexus 6P Build/OPP3.170518.006) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 6.0.1; Nexus 7 Build/MOB30X) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (compatible; MSIE 10.0; Windows Phone 8.0; Trident/6.0; IEMobile/10.0; ARM; Touch; NOKIA; Lumia 520)'
        }, {
            'user-agent': 'Mozilla/5.0 (MeeGo; NokiaN9) AppleWebKit/534.13 (KHTML, like Gecko) NokiaBrowser/8.5.0 Mobile Safari/534.13'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 9; Pixel 3 Build/PQ1A.181105.017.A1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/66.0.3359.158 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 10; Pixel 4) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/81.0.4044.138 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 11; Pixel 3) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/88.0.4324.181 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 5.0; SM-G900P Build/LRX21T) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0; Pixel 2 Build/OPD3.170816.012) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (Linux; Android 8.0.0; Pixel 2 XL Build/OPD1.170816.004) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/102.0.0.0 Mobile Safari/537.36'
        }, {
            'user-agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 10_3_1 like Mac OS X) AppleWebKit/603.1.30 (KHTML, like Gecko) Version/10.0 Mobile/14E304 Safari/602.1'
        }, {
            'user-agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1'
        }, {
            'user-agent': 'Mozilla/5.0 (iPad; CPU OS 11_0 like Mac OS X) AppleWebKit/604.1.34 (KHTML, like Gecko) Version/11.0 Mobile/15A5341f Safari/604.1'
        }, {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/80.0.3987.149 Safari/537.36'
        }
    ]

    headers = random.choice(headers_list)

    data = bytes(urllib.parse.urlencode({"name": "eric"}), encoding="utf-8")
    request = urllib.request.Request(url,data=data,headers=headers)
    html = ""
    session = requests.Session()
    retry = Retry(total=100,
                  backoff_factor=0.1,
                  status_forcelist=[500, 502, 503, 504])
    session.mount('http://', HTTPAdapter(max_retries=retry))
    session.mount('https://', HTTPAdapter(max_retries=retry))

    try:
        response = session.get(url, headers=headers, timeout=20)
        html = response.text
        return html
    except:
        while True:
            try:
                response = session.get(url, headers=headers, timeout=20)
                if response.status_code == 200:
                    html = response.text
                    return html

            except requests.exceptions.RequestException as e:
                print("Request failed, retrying:", url)
                html = ""
                continue

# 爬取页面
def getData(baseurl):
    # 使用 MediaWiki API 获取页面内容，避免 Cloudflare 验证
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
    
    print(f"正在通过 API 请求数据: {api_url}")
    
    try:
        response = requests.get(api_url, params=params, headers=headers, timeout=15)
        print(f"HTTP 响应状态码: {response.status_code}")
        
        if response.status_code != 200:
            print("API 请求失败，可能依然被拦截")
            return
        
        data = response.json()
        html = data.get("parse", {}).get("text", {}).get("*", "")
        
        if not html:
            print("错误：无法获取页面内容")
            return
        
        print(f"成功获取页面内容！长度: {len(html)} 字符")
        
    except requests.exceptions.RequestException as e:
        print(f"网络异常: {e}")
        return
    except Exception as e:
        print(f"解析数据失败: {e}")
        return
    
    bs = BeautifulSoup(html, "html.parser")

    # 更加稳健的查找方式：先找表格，再找 tbody
    table = bs.find('table', class_='wikitable')
    if not table:
        print("错误：找不到表格")
        return

    tbody = table.find('tbody')
    # 如果有 tbody 就用 tbody，没有就直接用 table
    listTwo = tbody.find_all('tr')[2:] if tbody else table.find_all('tr')[2:]

    idList = []
    with ThreadPoolExecutor() as executor:
        futures = [executor.submit(process_item, item1) for item1 in listTwo]
        for future in futures:
            res = future.result()
            if res:
                idList.append(res)

                # 后续去重和保存逻辑
    data_id_list = get_scene_ids()
    newList = []
    for data in data_id_list:
        for item in idList:
            # 这里的逻辑：判断场景ID和抓取到的角色ID是否匹配
            if (data == item["id"]) or (data - 300000 == item["id"]):
                newDict = item.copy()
                if data > 300000:
                    newDict['id'] = data
                newList.append(newDict)

    try:
        dataObj = {"charaData": newList}
        with open("data.json", 'w', encoding="utf-8") as fp:
            fp.write(json.dumps(dataObj, indent=2, ensure_ascii=False))
        print("=" * 50)
        print(f"成功更新 data.json")
        print(f"共抓取到 {len(idList)} 个角色")
        print(f"匹配到 {len(newList)} 个场景")
        print("=" * 50)
    except Exception as e:
        print(f"错误: 保存 data.json 时发生异常: {type(e).__name__}: {e}")


def process_item(item1):
    cells = item1.find_all('td')
    # 每个角色行有4个td
    if len(cells) < 4:
        return None

    res_dict = {}
    try:
        # ID no. 在第2列 (索引 1)
        res_dict['id'] = int(cells[1].get_text(strip=True))

        # 日本语在第3列 (索引 2)
        jap_link = cells[2].find('a')
        res_dict['name'] = clean_wiki_text(jap_link.get_text(strip=True) if jap_link else cells[2].get_text(strip=True))

        # 英语在第4列 (索引 3)
        eng_link = cells[3].find('a')
        res_dict['engName'] = clean_wiki_text(eng_link.get_text(strip=True) if eng_link else cells[3].get_text(strip=True))

    except (IndexError, ValueError) as e:
        # 打印错误行方便排查，但跳过不处理
        print(f"警告: 解析角色数据行失败: {type(e).__name__}: {e}")
        return None
    except Exception as e:
        print(f"错误: 处理角色数据时发生异常: {type(e).__name__}: {e}")
        return None
    return res_dict

def main():
    try:
        print("FKG Meta 生成工具启动")
        print(f"当前工作目录: {os.getcwd()}")
        print(f"Scenes 路径: {scenes_path}")
        print()
        
        baseurl = "https://flowerknight.fandom.com/wiki/List_of_Flower_Knights_by_ID"

        # 将时间间隔转换为天数
        YOUR_TIME_INTERVAL = 30  # 30天

        # 将时间间隔转换为秒
        time_interval_in_seconds = YOUR_TIME_INTERVAL * 24 * 60 * 60

        # 检查文件是否存在
        if os.path.isfile("data.json"):
            # 如果文件存在，则获取文件的修改时间
            file_time = os.path.getmtime("data.json")
            # 获取当前时间
            current_time = time.time()
            # 计算文件的年龄（以秒为单位）
            file_age = current_time - file_time
            file_age_days = file_age / (24 * 60 * 60)
            print(f"data.json 已存在，文件年龄: {file_age_days:.1f} 天")
            
            # 如果文件的年龄超过指定时间，则重新获取数据
            if file_age > time_interval_in_seconds:
                print(f"文件超过 {YOUR_TIME_INTERVAL} 天，需要更新")
                getData(baseurl)
            else:
                print(f"文件未超过 {YOUR_TIME_INTERVAL} 天，使用现有数据")
        else:
            # 如果文件不存在，则重新获取
            print("data.json 不存在，开始从网络获取数据")
            getData(baseurl)

        generate_meta()
        
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"\n\n程序发生未捕获的异常: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
    finally:
        input("\n按下Enter键退出...")

if __name__ == "__main__":
    main()
