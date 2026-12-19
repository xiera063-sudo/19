from __future__ import annotations

import json
from decimal import Decimal

from app.extensions import db
from app.models import AddonItem, FAQItem, ServiceArea, ServicePlan, SizeTier


SEED_PLANS = [
    {
        "slug": "daily-home",
        "name": "日常居家清潔",
        "category": "定期／單次",
        "badge": "最受歡迎",
        "base_price": 1800,
        "base_hours": Decimal("3.0"),
        "description": "針對客廳、臥室、廚房檯面與衛浴的例行深度維護，適合每週或雙週保養，維持明亮整潔的居家環境。",
        "highlights": [
            "全室地面吸塵與濕拖除塵",
            "廚房流理台、瓦斯爐外部去油污",
            "衛浴馬桶、洗手台與鏡面水垢清潔",
            "桌面、開關面板與踢腳板擦拭",
        ],
        "sort_order": 1,
    },
    {
        "slug": "deep-clean",
        "name": "深度大掃除",
        "category": "全面煥新",
        "badge": "推薦季節保養",
        "base_price": 3200,
        "base_hours": Decimal("5.0"),
        "description": "適合年前大掃除或久未徹底清潔的住宅，加強油煙污垢、陳年水垢、牆角與家具縫隙細節處理。",
        "highlights": [
            "包含日常居家清潔全數項目",
            "加強廚房牆面油垢與櫥櫃門片擦拭",
            "衛浴玻璃門、瓷磚縫隙除霉與刷洗",
            "內側窗溝、紗窗與冷氣濾網表層除塵",
        ],
        "sort_order": 2,
    },
    {
        "slug": "move-out",
        "name": "空屋退租清潔",
        "category": "點交專用",
        "badge": "房東驗收首選",
        "base_price": 3800,
        "base_hours": Decimal("6.0"),
        "description": "專為退租點交與新居入住前設計（限無大型雜物之空屋），讓櫥櫃內外、廚衛與陽台恢復交屋標準。",
        "highlights": [
            "全室空櫃、衣櫃與抽屜內外部擦拭",
            "廚房水槽、爐台、牆壁與排油煙機外觀",
            "衛浴全區去皂垢、除水垢與消毒",
            "前後陽台地板刷洗與落地窗內面清潔",
        ],
        "sort_order": 3,
    },
    {
        "slug": "post-renovation",
        "name": "裝潢後細清",
        "category": "工程收尾",
        "badge": "專業機具",
        "base_price": 4500,
        "base_hours": Decimal("7.0"),
        "description": "針對新裝潢或翻修完成的空間，使用工業吸塵設備清除粉塵、殘膠與油漆點，打造安心入住環境。",
        "highlights": [
            "天花板層板、櫃體內部與溝槽粉塵清除",
            "玻璃、門框與窗軌殘膠與保護貼痕跡處理",
            "建材表面漆點與水泥灰輕柔刮除",
            "全室分區吸塵與多道濕擦收尾",
        ],
        "sort_order": 4,
    },
]

SEED_SIZE_TIERS = [
    {
        "code": "xs-10",
        "label": "10 坪以下",
        "description": "獨立套房 / 小型工作室",
        "extra_price": 0,
        "extra_hours": Decimal("0.0"),
        "sort_order": 1,
    },
    {
        "code": "s-20",
        "label": "11 – 20 坪",
        "description": "一房一廳 / 兩房一廳",
        "extra_price": 400,
        "extra_hours": Decimal("0.5"),
        "sort_order": 2,
    },
    {
        "code": "m-35",
        "label": "21 – 35 坪",
        "description": "標準三房兩廳家庭空間",
        "extra_price": 900,
        "extra_hours": Decimal("1.5"),
        "sort_order": 3,
    },
    {
        "code": "l-50",
        "label": "36 – 50 坪",
        "description": "大坪數三至四房 / 樓中樓",
        "extra_price": 1600,
        "extra_hours": Decimal("2.5"),
        "sort_order": 4,
    },
    {
        "code": "xl-51",
        "label": "51 坪以上",
        "description": "預估基礎加價，現場複勘後確認最終報價",
        "extra_price": 2400,
        "extra_hours": Decimal("3.5"),
        "sort_order": 5,
    },
]

SEED_ADDONS = [
    {
        "code": "fridge-interior",
        "name": "冰箱內部深層清潔",
        "description": "層板拆卸刷洗、異味消除與門條溝槽清理（請先清空食材）",
        "price": 600,
        "extra_hours": Decimal("0.5"),
        "unit_label": "台",
        "sort_order": 1,
    },
    {
        "code": "oven-clean",
        "name": "烤箱 / 微波爐內部去油",
        "description": "使用食品級安全除油劑清除焦垢與油斑",
        "price": 450,
        "extra_hours": Decimal("0.5"),
        "unit_label": "台",
        "sort_order": 2,
    },
    {
        "code": "range-hood",
        "name": "抽油煙機表面與濾網去油",
        "description": "油網浸泡去油、集油杯與機殼內緣擦拭（不含拆解馬達）",
        "price": 750,
        "extra_hours": Decimal("1.0"),
        "unit_label": "台",
        "sort_order": 3,
    },
    {
        "code": "balcony-window",
        "name": "陽台落地窗與紗窗加強",
        "description": "單一陽台內外側安全範圍玻璃擦拭、窗溝與紗窗清洗",
        "price": 700,
        "extra_hours": Decimal("1.0"),
        "unit_label": "處",
        "sort_order": 4,
    },
    {
        "code": "mattress-mite",
        "name": "床墊 UV 除蟎吸塵",
        "description": "雙人床墊正反面高頻拍打與 HEPA 過濾吸蟎",
        "price": 650,
        "extra_hours": Decimal("0.5"),
        "unit_label": "張",
        "sort_order": 5,
    },
    {
        "code": "pet-hair",
        "name": "寵物家庭毛髮加強處理",
        "description": "沙發縫隙、織品與牆角細毛深度吸附與低敏清潔劑",
        "price": 500,
        "extra_hours": Decimal("0.5"),
        "unit_label": "次",
        "sort_order": 6,
    },
]

SEED_AREAS = [
    # 台北市（全區免車馬費）
    ("台北市", "中正區", 0, True, "市中心核心區，免車馬費"),
    ("台北市", "大安區", 0, True, "市中心核心區，免車馬費"),
    ("台北市", "信義區", 0, True, "市中心核心區，免車馬費"),
    ("台北市", "松山區", 0, True, "市中心核心區，免車馬費"),
    ("台北市", "中山區", 0, True, "市中心核心區，免車馬費"),
    ("台北市", "萬華區", 0, True, "免車馬費"),
    ("台北市", "大同區", 0, True, "免車馬費"),
    ("台北市", "內湖區", 0, True, "免車馬費"),
    ("台北市", "南港區", 0, True, "免車馬費"),
    ("台北市", "士林區", 0, True, "山區路段（陽明山）另行報價"),
    ("台北市", "北投區", 0, True, "山區路段另行報價"),
    ("台北市", "文山區", 0, True, "免車馬費"),
    # 新北市
    ("新北市", "板橋區", 0, True, "核心區，免車馬費"),
    ("新北市", "中和區", 0, True, "核心區，免車馬費"),
    ("新北市", "永和區", 0, True, "核心區，免車馬費"),
    ("新北市", "新莊區", 0, True, "免車馬費"),
    ("新北市", "三重區", 0, True, "免車馬費"),
    ("新北市", "蘆洲區", 0, True, "免車馬費"),
    ("新北市", "新店區", 0, True, "安坑／山區外圍另洽"),
    ("新北市", "土城區", 150, True, "酌收單次交通補貼 NT$150"),
    ("新北市", "汐止區", 150, True, "酌收單次交通補貼 NT$150"),
    ("新北市", "林口區", 250, True, "酌收單次交通補貼 NT$250"),
    ("新北市", "淡水區", 250, True, "酌收單次交通補貼 NT$250"),
    ("新北市", "三峽區", 300, True, "酌收單次交通補貼 NT$300"),
    ("新北市", "瑞芳區", 0, False, "目前尚未開放，預計下季擴點"),
    # 桃園市
    ("桃園市", "桃園區", 300, True, "跨區服務，單次車馬費 NT$300"),
    ("桃園市", "龜山區", 250, True, "近林口長庚生活圈，單次 NT$250"),
    ("桃園市", "蘆竹區", 300, True, "跨區服務，單次車馬費 NT$300"),
    ("桃園市", "中壢區", 350, True, "跨區服務，單次車馬費 NT$350"),
    ("桃園市", "八德區", 350, True, "跨區服務，單次車馬費 NT$350"),
    ("桃園市", "大溪區", 0, False, "目前尚未開放常態預約"),
]

SEED_FAQS = [
    (
        "工具與清潔劑",
        "需要自己準備清潔工具或清潔劑嗎？",
        "不需要。我們的服務人員會自備基本擦拭布、刷具、環保中性清潔劑與輕型清潔用品。若家中有高價石材、實木地板專用保養劑，或習慣使用指定吸塵器，也歡迎現場提供並提醒我們。",
    ),
    (
        "工具與清潔劑",
        "家裡有小孩或毛小孩，清潔劑會不會太刺激？",
        "晴朗家事預設使用低敏、無磷且符合環保標章之中性清潔劑。若有嬰幼兒爬行區或寵物活動空間，預約時可在備註欄告訴我們，團隊會特別加強清水二次擦拭。",
    ),
    (
        "預約與付款",
        "送出預約表單後就算預約成功嗎？",
        "送出後系統會立即產生專屬「預約編號」（例如 CL-20261219-XXXX），狀態為「待確認」。專員會於營業時間 2 小時內以電話或簡訊與您核對時段、現場需求與最終預估金額，確認無誤後轉為「已確認」。",
    ),
    (
        "預約與付款",
        "需要線上刷卡或先付訂金嗎？",
        "不需要。本網站採用免註冊預約，所有方案皆於**服務完工並由您驗收滿意後，現場支付現金或銀行轉帳**即可。",
    ),
    (
        "預約與付款",
        "網頁上的試算金額就是最終價格嗎？",
        "試算金額依據「方案基礎價 + 坪數級距 + 加購項目 + 地區車馬費」計算，適用於一般居家狀況。若現場有重度囤積、陳年霉斑、挑高玻璃或未事前勾選的加購項目，專員會於開工前與您確認是否調整時數或費用，絕不會未告知就加價。",
    ),
    (
        "改期與取消",
        "臨時需要改期或取消，會收取費用嗎？",
        "服務開始前 24 小時（含）通知改期或取消皆**完全免費**。若於服務前 24 小時內臨時取消或服務人員抵達後無人應門，將酌收車馬空趟費 NT$300。可透過電話或 LINE 官方帳號提供預約編號辦理。",
    ),
    (
        "服務範圍與保障",
        "哪些項目不在一般居家清潔範圍內？",
        "基於人身安全與專業分工，以下項目恕不施作：高空外側玻璃／外牆清潔、需拆卸冷氣或抽油煙機馬達內部之工程、重型家具搬移、除蟲消殺、醫療或排泄物等生物性危害清理。",
    ),
    (
        "服務範圍與保障",
        "如果不小心損壞家中物品或覺得沒清乾淨怎麼辦？",
        "我們每位服務人員皆通過良民證審核並投保公共意外責任險。完工後 24 小時內若發現遺漏項目，請拍照聯繫客服，我們將盡速安排免費返工補強；若發生損壞，亦依保險與賠償流程負責到底。",
    ),
]


def seed_all() -> None:
    """Idempotently insert realistic demo data without overwriting existing records."""
    for data in SEED_PLANS:
        existing = ServicePlan.query.filter_by(slug=data["slug"]).first()
        if not existing:
            db.session.add(
                ServicePlan(
                    slug=data["slug"],
                    name=data["name"],
                    category=data["category"],
                    badge=data["badge"],
                    base_price=data["base_price"],
                    base_hours=data["base_hours"],
                    description=data["description"],
                    highlights_json=json.dumps(data["highlights"], ensure_ascii=False),
                    is_active=True,
                    sort_order=data["sort_order"],
                )
            )

    for data in SEED_SIZE_TIERS:
        if not SizeTier.query.filter_by(code=data["code"]).first():
            db.session.add(SizeTier(**data))

    for data in SEED_ADDONS:
        if not AddonItem.query.filter_by(code=data["code"]).first():
            db.session.add(AddonItem(is_active=True, **data))

    for idx, (city, district, fee, is_served, note) in enumerate(SEED_AREAS, start=1):
        if not ServiceArea.query.filter_by(city=city, district=district).first():
            db.session.add(
                ServiceArea(
                    city=city,
                    district=district,
                    travel_fee=fee,
                    is_served=is_served,
                    note=note,
                    sort_order=idx,
                )
            )

    if FAQItem.query.count() == 0:
        for idx, (category, question, answer) in enumerate(SEED_FAQS, start=1):
            db.session.add(
                FAQItem(
                    category=category,
                    question=question,
                    answer=answer,
                    sort_order=idx,
                    is_active=True,
                )
            )

    db.session.commit()
