import requests
from bs4 import BeautifulSoup
import json
import re
import os
from datetime import datetime

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# 商品マスタ（キーワードで各店ページとマッチング）
PRODUCTS = [
    {'id':'sw2_white',   'model':'switch2','label':'Switch 2','variant':'本体 ホワイト',                        'retail':49980, 'keywords':['switch 2','スイッチ2','switch2'], 'exclude':['マリオ','mario']},
    {'id':'sw2_mario',   'model':'switch2','label':'Switch 2','variant':'マリオカートワールドセット',              'retail':79980, 'keywords':['マリオカート','mariokart','mario kart']},
    {'id':'oled_white',  'model':'oled',   'label':'OLED',    'variant':'ホワイトセット',                        'retail':37980, 'keywords':['有機el','oled','有機ＥＬ'], 'color':['ホワイト','white']},
    {'id':'oled_neon',   'model':'oled',   'label':'OLED',    'variant':'ネオンレッド・ネオンブルー',              'retail':37980, 'keywords':['有機el','oled','有機ＥＬ'], 'color':['ネオン']},
    {'id':'oled_sv',     'model':'oled',   'label':'OLED',    'variant':'スカーレット・バイオレット エディション',  'retail':37980, 'keywords':['スカーレット','バイオレット','scarlet']},
    {'id':'sw_neon',     'model':'switch', 'label':'Switch',  'variant':'ネオンレッド・ネオンブルー',              'retail':32978, 'keywords':['ネオンレッド'], 'exclude':['有機','oled','lite','ライト']},
    {'id':'sw_gray',     'model':'switch', 'label':'Switch',  'variant':'グレー',                               'retail':32978, 'keywords':['グレー','gray'], 'exclude':['有機','oled','lite','ライト']},
    {'id':'lite_yellow', 'model':'lite',   'label':'Lite',    'variant':'イエロー',                             'retail':21978, 'keywords':['lite','ライト'], 'color':['イエロー','yellow']},
    {'id':'lite_gray',   'model':'lite',   'label':'Lite',    'variant':'グレー',                               'retail':21978, 'keywords':['lite','ライト'], 'color':['グレー','gray']},
    {'id':'lite_coral',  'model':'lite',   'label':'Lite',    'variant':'コーラル',                             'retail':21978, 'keywords':['lite','ライト'], 'color':['コーラル','coral']},
    {'id':'lite_turq',   'model':'lite',   'label':'Lite',    'variant':'ターコイズ',                           'retail':21978, 'keywords':['lite','ライト'], 'color':['ターコイズ','turquoise']},
    {'id':'lite_blue',   'model':'lite',   'label':'Lite',    'variant':'ブルー',                               'retail':21978, 'keywords':['lite','ライト'], 'color':['ブルー','blue'], 'exclude':['ネオン']},
]

SHOPS = {
    'mix':     'https://mobile-mix.jp/?category=7',
    'kaikyo':  'https://www.mobile-ichiban.com/Prod/1/01/',
    'ichome':  'https://www.1-chome.com/mobile?category=RGNg976kptBN7UjF',
    'homura':  'https://kaitori-homura.com/products?q%5Bproduct_sub_category_product_category_id_eq%5D=9',
    'rudeya':  'https://kaitori-rudeya.com/search/index/Switch/-/-/-',
    'rakuen':  'https://www.keitairakuen.com/product-category/game/',
    'wiki':    'https://iphonekaitori.tokyo/series/switch',
    'mobaste': 'https://pastec.net/switch/',
    'mori':    'https://www.morimori-kaitori.jp/category/04',
    'shouten': 'https://www.kaitorishouten-co.jp/category/1/18',
    'kukan':   'https://somurie-kaitori.com/products?category=2',
}

def fetch(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.encoding = r.apparent_encoding
        return BeautifulSoup(r.text, 'html.parser')
    except Exception as e:
        print(f'  ERROR fetching {url}: {e}')
        return None

def extract_price(text):
    """テキストから価格（円）を抽出"""
    text = text.replace(',', '').replace('，', '').replace('￥', '').replace('¥', '')
    m = re.search(r'(\d{4,6})', text)
    return int(m.group(1)) if m else 0

def match_product(name_text, product):
    """商品名テキストが対象商品にマッチするか判定"""
    t = name_text.lower()
    # Switch関連でなければスキップ
    if not any(k in t for k in ['switch','スイッチ']):
        return False
    # キーワードマッチ
    if not any(k.lower() in t for k in product.get('keywords', [])):
        return False
    # カラーマッチ（指定がある場合）
    if product.get('color') and not any(c.lower() in t for c in product['color']):
        return False
    # 除外ワード
    if any(ex.lower() in t for ex in product.get('exclude', [])):
        return False
    return True

def scrape_shop(shop_id, url):
    """1店舗をスクレイピングして {product_id: price} を返す"""
    print(f'Scraping {shop_id}...')
    soup = fetch(url)
    if not soup:
        return {}

    results = {}
    # テキスト+価格のペアをページ全体から収集
    # 商品名と価格が隣接するケースに対応するため、テキストブロック単位で探索
    candidates = []
    for tag in soup.find_all(['tr','li','div','article','td'], limit=2000):
        text = tag.get_text(' ', strip=True)
        if len(text) < 5 or len(text) > 300:
            continue
        if not any(k in text.lower() for k in ['switch','スイッチ']):
            continue
        price = extract_price(text)
        if price >= 5000:
            candidates.append((text, price))

    # 各商品に対してベストマッチを選ぶ
    for product in PRODUCTS:
        matched = [(t, p) for t, p in candidates if match_product(t, product)]
        if matched:
            # 最高価格を採用（同一商品の複数条件表示に対応）
            best = max(matched, key=lambda x: x[1])
            results[product['id']] = best[1]
            print(f"  [{product['variant']}] => {best[1]:,}円  ({best[0][:60]})")
        else:
            results[product['id']] = 0

    return results

def main():
    now = datetime.now().strftime('%Y/%m/%d %H:%M')

    # 前回データ読み込み
    prev = {}
    if os.path.exists('prices.json'):
        with open('prices.json', encoding='utf-8') as f:
            prev = json.load(f)

    # 全店スクレイピング
    all_prices = {}
    timestamps = {}
    for shop_id, url in SHOPS.items():
        all_prices[shop_id] = scrape_shop(shop_id, url)
        timestamps[shop_id] = now

    # 保存
    save_data = {'prices': all_prices, 'timestamps': timestamps, 'updated': now}
    with open('prices.json', 'w', encoding='utf-8') as f:
        json.dump(save_data, f, ensure_ascii=False, indent=2)
    print(f'\n価格データを prices.json に保存しました')

    # rows JSON生成
    SHOP_ORDER = ['mix','kaikyo','ichome','homura','rudeya','rakuen','wiki','mobaste','mori','shouten','kukan']
    rows = []
    first_of_model = {}
    for product in PRODUCTS:
        pid = product['id']
        prices = {s: all_prices[s].get(pid, 0) for s in SHOP_ORDER}
        diff = {}
        if prev:
            prev_prices = {s: prev.get('prices', {}).get(s, {}).get(pid, 0) for s in SHOP_ORDER}
            for s in SHOP_ORDER:
                d = prices[s] - prev_prices[s]
                if d != 0:
                    diff[s] = d

        model = product['model']
        is_first = model not in first_of_model
        if is_first:
            first_of_model[model] = True

        rows.append({
            'model': model,
            'label': product['label'],
            'variant': product['variant'],
            'retail': product['retail'],
            'modelStart': 1 if is_first else 0,
            'prices': prices,
            'diff': diff,
            'stock': ['-','-','-','-','-'],  # 在庫は手動更新
        })

    # HTML生成
    with open('switch_kaitori_template.html', encoding='utf-8') as f:
        html = f.read()

    rows_json = json.dumps(rows, ensure_ascii=False)
    html = html.replace('__ROWS_JSON__', rows_json)
    html = html.replace('__TS_store__', now)
    for shop_id in SHOP_ORDER:
        html = html.replace(f'__TS_{shop_id}__', timestamps.get(shop_id, '-'))

    with open('switch_kaitori.html', 'w', encoding='utf-8') as f:
        f.write(html)
    print(f'switch_kaitori.html を生成しました！')
    print(f'ブラウザで開いて確認してください: switch_kaitori.html')

if __name__ == '__main__':
    main()
