import flet as ft
import sqlite3
from datetime import datetime
from pathlib import Path

# ==================== 数据层 ====================

SCENE_TYPES = [
    ("FALL", "高坠",
     "两点一线：起坠点、落地点、坠落路径。必须测量垂直高度与水平位移；"
     "起坠点蹬踏痕、指印朝向是判断“如何离开起坠点”的关键。"),
    ("HANGING", "缢死",
     "索沟提空与八字不交是鉴别自缢与勒死的核心；绳结必须原位固定，不拆解。"
     "扼死伪装自缢时，索沟下方或颈侧可检见指压痕和新月形划痕。"),
    ("DROWNING", "溺死",
     "口鼻蕈样泡沫、手中异物、鹅皮样改变是生前入水的重要指征；"
     "泡沫会随死后时间消失，必须优先拍摄。入水点勘验不可省略。"),
    ("INJURY", "机械性损伤",
     "脱衣前原位固定，逐一记录损伤的部位、形态、大小、方向、生活反应，"
     "并与衣着破损逐一对位；血迹分布形态是推断致伤方式的重要依据。"),
    ("SUDDEN", "猝死",
     "尸表常缺乏显性损伤，重点是隐蔽部位排查：注射针眼、掐痕、口鼻捂压痕。"
     "结论应写“待毒物检验及案情调查后综合判定”，不轻易下自然死亡结论。"),
]

PHOTO_ITEMS = {
    "FALL": [
        ("方位", "起坠建筑及周边环境全貌", "广角，含固定参照物，反映建筑与地面关系"),
        ("方位", "落地点与起坠点的空间对应关系", "从落地点仰拍起坠点，或从起坠点俯拍落地点"),
        ("概貌", "起坠点所在楼层/窗口/天台的整体状态", "含窗户开闭、防护栏、门锁状态"),
        ("重点部位", "起坠点可踏踏面、窗台、栏杆、攀爬路径",
         "低角度侧光，重点寻找蹬踏痕、指纹、擦蹭痕；注意指印/脚尖朝向"),
        ("重点部位", "落地点尸体位置、姿势及周围地面",
         "必须含垂直投影参照物，用于测量水平位移"),
        ("重点部位", "坠落空间中的突出物（电线、树枝、管道、空调外机）",
         "逐一检查有无毛发、血迹、衣物纤维"),
        ("细目", "起坠点蹬踏痕、指纹、微量物证", "比例尺，垂直于痕迹平面，主体不小于画面2/3"),
        ("细目", "尸体每一处损伤", "比例尺平行/垂直于损伤长轴，同时拍摄衣着对应破损"),
        ("细目", "落地点周围散落物（手表、钥匙、手机、鞋只）",
         "原位拍照后再提取；手表停走时间对推断坠落时刻有价值"),
    ],
    "HANGING": [
        ("方位", "缢吊场所及悬挂点与地面的空间关系", "含悬挂点高度、尸体悬空/半悬状态"),
        ("概貌", "悬挂点、绳索、绳结、尸体整体姿势",
         "绳结类型、系法、位置必须原位固定，不拆解"),
        ("重点部位", "颈部索沟正位、左右侧位、仰位",
         "多角度，含比例尺；重点反映着力处深度与向两侧提空的过程"),
        ("重点部位", "绳索与颈部的接触关系", "绳索走向、绕颈圈数、有无交叉"),
        ("细目", "索沟提空区域（耳后/枕部）", "低角度侧光，显示索沟逐渐变浅消失的形态"),
        ("细目", "索沟周围生活反应（水泡、表皮剥脱、皮下出血）", "侧光，比例尺，记录范围和程度"),
        ("细目", "悬挂点绳结及绳索固定方式", "原位拍照，不改变绳结原始状态"),
        ("细目", "口鼻部及球睑结膜", "窒息征象，尽早拍摄；蕈状泡沫和出血点可随时间减弱"),
    ],
    "DROWNING": [
        ("优先细目", "口鼻部蕈样泡沫",
         "必须在尸体新鲜状态下优先拍摄；记录颜色、性状、量；必要时轻压胸腹观察泡沫溢出"),
        ("优先细目", "手中异物（水草、泥沙、石块）", "记录异物种类和嵌顿位置，原位拍照后再提取"),
        ("方位", "水域及岸边环境", "显示可能的入水点、水流方向、沿岸滑痕/足迹"),
        ("概貌", "尸体在水中/岸边整体状态", "含体位、衣着浸湿范围、手中是否抓有异物"),
        ("重点部位", "手足皮肤浸渍皱缩（鹅皮样改变）", "含比例尺，记录范围和程度"),
        ("细目", "口鼻腔泡沫（近距离）", "侧光，显示泡沫性状，比例尺"),
        ("细目", "指甲缝及手中嵌顿物", "比例尺，记录种类"),
        ("细目", "体表损伤", "需与水中障碍物（岩石、船只、动物）造成的损伤鉴别"),
    ],
    "INJURY": [
        ("方位", "现场全貌及周围环境", "含血迹分布的大范围概貌"),
        ("概貌", "尸体原始体位、姿势及衣着整体状态", "脱衣前拍摄；先标划尸体位置再拍照"),
        ("概貌", "衣着整体及血迹浸染范围", "从外向内逐层拍摄，不先行脱衣"),
        ("重点部位", "每一处体表损伤的概貌", "含损伤与周围解剖学标志的相对位置"),
        ("重点部位", "衣着对应破损（如存在）", "破损部位、范围、数目、方向，与体表损伤逐一对位"),
        ("细目", "每一处损伤的形态、大小、方向、生活反应",
         "垂直于损伤平面，比例尺，主体不小于画面2/3"),
        ("细目", "创缘、创角、创壁特征（锐器/钝器鉴别）", "侧光和垂直光结合，反映创的立体形态"),
        ("细目", "血迹分布形态（喷溅、流注、滴落、擦拭）", "含参照物，记录方向和范围"),
    ],
    "SUDDEN": [
        ("方位", "发现尸体的场所及周边环境", "含场所性质（住所/工作地/公共场所）及物品摆放"),
        ("概貌", "尸体体位、姿势及衣着", "脱衣前拍摄；注意有无被移动、擦洗或整理过的痕迹"),
        ("重点部位", "口鼻周围", "有无捂压痕、苍白区、分泌物；口唇黏膜有无损伤"),
        ("重点部位", "双侧腋窝、肘窝、腕部、手背、足背、腹股沟",
         "逐一排查注射针眼；记录位置、数量、周围皮肤青紫"),
        ("重点部位", "会阴部、指（趾）间、头皮（必要时剃发）", "隐蔽部位损伤和异物"),
        ("细目", "发现的每一处注射针眼/掐痕/微小损伤", "比例尺，侧光，记录形态和周围反应"),
        ("细目", "双手指甲床颜色及指甲缝", "紫绀程度；指甲缝异物"),
    ],
}

QC_RULES = {
    "FALL": [
        ("拍照", "落地点照片未包含可测量水平位移的垂直投影参照物",
         "高坠死亡方式判断依赖垂直高度与水平距离的对应关系。缺少参照物时，坠落轨迹无法在后期复核。", "阻断"),
        ("拍照", "起坠点可踏踏面/窗台/栏杆未做低角度侧光细目",
         "蹬踏痕、擦蹭痕、指纹是判断“死者以何种方式离开起坠点”的关键证据，平光拍摄极易遗漏。", "警告"),
        ("勘查", "未记录坠落空间中的突出物及其上的微量物证",
         "坠落路径上的障碍物可能解释损伤形成顺序和衣着破损原因。未勘验则损伤分析缺少空间维度。", "警告"),
        ("尸表", "体表损伤未与衣着对应破损逐一对位",
         "高坠伤的分布特征（集中于身体一侧、一次性暴力形成）需要衣着破损佐证；不对位则无法排除死后抛尸。", "警告"),
        ("性质判断", "仅凭尸表损伤即认定自杀或意外，未结合起坠点痕迹与坠落空间",
         "高坠尸体损伤在自杀、他杀后伪装、意外之间可能无差异。死亡方式必须综合起坠点蹬踏痕、坠落空间障碍物、落地点位移和案情调查。", "阻断"),
    ],
    "HANGING": [
        ("尸表", "索沟描述缺少“提空现象”或“八字不交”的观察",
         "典型自缢索沟从着力处向两侧斜行向上，至耳后/枕部提空消失；勒沟则基本呈环形水平闭合。缺少提空观察，缢死与勒死的尸表鉴别失去核心依据。", "阻断"),
        ("勘查", "悬挂点绳结未在原位拍照固定即拆解",
         "绳结类型、系法、位置是判断自缢/他杀缢尸/意外的重要物证；拆解后无法复原原始受力状态。", "阻断"),
        ("尸表", "未记录索沟周围生活反应（水泡、表皮剥脱、皮下出血）",
         "生活反应是判断生前缢吊的依据；完全缺失时无法排除死后悬尸。", "警告"),
        ("尸表", "未排查索沟以外的颈部损伤（扼痕、指甲划痕）",
         "扼死伪装自缢的案例中，索沟下方或颈侧可检见类圆形指压痕和新月形指甲划痕，是推翻“单纯自缢”的关键。", "警告"),
        ("性质判断", "未结合索沟形态、绳结、现场有无搏斗/攀爬痕迹即认定自杀",
         "缢死死亡方式判断需要索沟提空、绳结原位状态、悬挂点可达性、现场有无他人痕迹共同支持；仅凭“悬吊”不能定性。", "警告"),
    ],
    "DROWNING": [
        ("拍照", "未在尸体新鲜状态下优先拍摄口鼻部蕈样泡沫",
         "蕈样泡沫是生前溺死较确切的体表征象，但随死后时间延长可消失或减弱。现场未优先固定则后期无法补拍。", "阻断"),
        ("尸表", "未记录手中异物（水草、泥沙、石块）",
         "手中抓有水中异物是生前入水并挣扎的生活反应证据，对鉴别生前溺死与死后抛尸入水有重要价值。", "阻断"),
        ("勘查", "未勘验/记录可能的入水地点及沿岸痕迹",
         "溺死现场不能只检验尸体。入水点的足迹、滑痕、遗留物对判断死亡方式不可或缺。", "警告"),
        ("尸表", "未记录手足鹅皮样改变的范围和程度",
         "鹅皮样改变是水中浸泡的非特异性征象，但其分布和程度有助于推断入水时手足是否裸露、浸泡时间。", "提示"),
    ],
    "INJURY": [
        ("尸表", "未在脱衣/擦洗前固定尸体原始状态及衣着—体表对应关系",
         "GA/T 147—2019 6.2.1 要求先对原始状态检验、描述、拍照、取样，再擦洗检验。顺序颠倒后衣着与损伤的对位关系不可逆丢失。", "阻断"),
        ("尸表", "损伤记录缺少形态、大小、方向或生活反应中的任一项",
         "GA/T 168 7.3.1 要求损伤检查包括部位、形态、大小、方向及生活反应。缺项将直接影响致伤物推断和生前伤/死后伤判断。", "警告"),
        ("拍照", "细目照相未垂直于损伤平面或主体小于画面2/3",
         "损伤的形态和测量数据在倾斜拍摄或主体过小时失去复核价值。", "警告"),
        ("性质判断", "未将损伤形态与可能的致伤物进行对应分析即下结论",
         "机械性损伤的死亡方式判断依赖于损伤—致伤物—现场三者的一致性分析；孤立描述损伤而不做对应推断，结论缺乏基础。", "提示"),
    ],
    "SUDDEN": [
        ("尸表", "隐蔽部位（腋窝、会阴、指间、头皮、腹股沟）未逐一排查并记录注射针眼/掐痕/捂压痕",
         "猝死尸表常缺乏显性损伤。注射针眼、掐痕、口鼻捂压痕是识别医疗事件、窒息、中毒等非自然死亡的关键；遗漏则可能将非自然死亡误判为猝死。GA/T 170—2019 6.6.2 要求系统检验隐蔽部位。", "阻断"),
        ("性质判断", "在缺乏毒物检验和完整病史的情况下，仅凭尸表“阴性”即认定自然死亡",
         "部分中毒、体位性窒息或轻微外力致死案例在尸表上可表现为阴性。死亡方式应写“待毒物检验及案情调查后综合判定”。", "阻断"),
        ("拍照", "未对发现的注射针眼/微小损伤做比例尺侧光细目",
         "针眼和掐痕的形态、大小、周围反应是鉴别的关键；无比例尺侧光照片难以复核。", "警告"),
    ],
    "GENERAL": [
        ("尸表", "尸体原始状态未在搬动/擦洗前先行拍照固定",
         "GA/T 147—2019 6.2.1 要求先检验、描述、拍照、取样，再擦洗重新检验。顺序颠倒可能造成物证不可逆损失。", "阻断"),
        ("拍照", "细目照相未放置比例尺或主体小于画面2/3",
         "细目照相应贴放比例尺，被拍摄主体不小于画面2/3。不符合此要求的照片在鉴定和质证中证明力显著降低。", "警告"),
        ("拍照", "死亡两人以上未先编号再逐一拍照",
         "多人死亡现场未编号会导致照片与尸体身份无法对应，属于不可补救的证据缺陷。", "阻断"),
        ("性质判断", "死亡方式结论未注明“待查/依据不足”",
         "尸表信息不足以确定死亡方式时，应明确写“待查”或“依据现有尸表检查不能确定”，而非强行推断。", "提示"),
    ],
}

BASE_BODY = [
    ("衣着", "衣着顺序与穿着反常", "GA/T 147—2019 6.1.1—6.1.2"),
    ("衣着", "衣着破损与体表损伤对位", "GA/T 147—2019 6.1.5"),
    ("头面部", "头颅形状与头皮损伤", "GA/T 147—2019 6.4.1.1"),
    ("头面部", "球睑结膜出血点", "GA/T 150—2019 5.2"),
    ("颈部", "颈部活动度与浅表淋巴结", "GA/T 147—2019 6.4.2"),
    ("胸部", "胸廓形状与肋骨骨折", "GA/T 147—2019 6.4.3"),
    ("四肢", "畸形、反常活动、骨折", "GA/T 147—2019 6.4.7"),
    ("四肢", "注射针眼（隐蔽部位）", "GA/T 147—2019 6.6.2"),
]

EXTRA_BODY = {
    "FALL": [
        ("损伤模式", "损伤是否集中于身体一侧、是否可用一次外力解释（除外中间障碍物及地面翻滚）",
         "高坠伤“偏于一侧、一次形成”特征"),
        ("损伤模式", "体表损伤是否相对较轻而内部损伤重（外轻内重）", "高坠伤“外轻内重”特征"),
        ("衣着", "衣着崩裂、腰带断裂的位置、方向及与受力方向的关系", "GA/T 147—2019 6.1.5 衣着破损检验"),
        ("随身物品", "手表停走时间（与报案/发现时间比对）、手机状态、鞋只脱落情况",
         "高坠专项；手表停走时间对推断坠落时刻有参考价值"),
        ("骨折", "四肢长骨、骨盆、脊柱、肋骨骨折的触扣情况", "GA/T 168 7.3.1；高坠常伴复合性骨折"),
    ],
    "HANGING": [
        ("颈部", "索沟位置与走向：由颈前向侧、后部观察，索沟是否有提空及其位置", "GA/T 150—2019 5.4.1"),
        ("颈部", "索沟数目：两条以上时记录各索沟的相互位置关系", "GA/T 150—2019 5.4.1"),
        ("颈部", "索沟形态：宽度、长度、颜色、深浅差异；有无反映绳索表面纹理的花纹样印痕", "GA/T 150—2019 5.4.1"),
        ("颈部", "索沟边缘有无出血点、水疱、表皮剥脱；周围有无结打印痕或皮肤损伤", "GA/T 150—2019 5.4.1"),
        ("颈部", "扼痕：位置、形态、分布（索沟以外的颈部损伤）", "GA/T 150—2019 5.4.2"),
        ("颈部", "缢吊距离：指尖至足跟（双手上举）、索沟至足跟、索沟至坐骨结节", "GA/T 150—2019 5.1"),
        ("头面部", "球睑结膜出血点（近穹隆部、内外眦）；口鼻蕈状泡沫；指（趾）甲床紫绀", "GA/T 150—2019 5.2"),
    ],
    "DROWNING": [
        ("头面部", "口鼻腔泡沫：颜色（白色/粉红色）、性状、量；轻压胸腹部是否再现",
         "GA/T 150—2019 5.2；SF/Z JD0101002—2015 7.4.1"),
        ("四肢", "手中异物：水草、树枝、泥沙等种类、数量、嵌顿位置；指甲缝内有无泥沙嵌入",
         "GA/T 150—2019 5.1；SF/Z JD0101002—2015 7.4.1"),
        ("四肢", "手足皮肤浸渍皱缩（鸡皮样/鹅皮样改变）的范围和程度", "GA/T 150—2019 5.1"),
        ("全身", "体表损伤：与水中障碍物（岩石、船只、动物）损伤鉴别；损伤周围有无生前伤的生活反应",
         "SF/Z JD0101002—2015 7.4.1；GA/T 150—2019 5.5"),
        ("四肢", "指甲/皮肤缺损：有无指甲缺失、皮肤缺损", "SF/Z JD0101002—2015 7.4.1"),
    ],
    "INJURY": [
        ("每一处损伤", "部位、类型（擦伤/挫伤/创/骨折）、大小、方向", "GA/T 168 7.3.1"),
        ("擦伤", "部位、方向、大小、形状及颜色", "GA/T 168 7.3.1"),
        ("挫伤", "部位、大小、形状；从颜色估计挫伤深度", "GA/T 168 7.3.1"),
        ("创", "部位、大小、创角/创缘/创壁特征；多个创之间的位置关系（平行、贯通等）", "GA/T 168 7.3.1"),
        ("骨折", "触扣骨折情况；四肢骨折时可考虑X线/CT辅助", "GA/T 168 7.3.1；SF/Z JD0101002—2015 4.4.4.9"),
        ("血迹", "喷溅、流注、滴落、擦拭、血泊的位置、形态、方向、范围；结合衣着和体表估计出血量",
         "SF/Z JD0101002—2015 4.4.4.3"),
        ("防卫伤", "前臂、手部、上臂的擦挫伤和创", "生前搏斗提示"),
    ],
    "SUDDEN": [
        ("尸体现象", "尸斑、尸僵的分布是否与现场尸体原始体位相吻合", "GA/T 150—2019 5.1"),
        ("隐蔽部位", "腋窝、肘窝、腕部、手背、足背、腹股沟逐一排查注射针眼；记录周围有无出血、水肿",
         "GA/T 170—2019 6.6.2"),
        ("隐蔽部位", "无法查实的针眼/针眼状损伤：是否提取该部位皮肤及皮下组织送检", "GA/T 170—2019 6.6.2"),
        ("头面部", "口鼻周围有无捂压痕、苍白区、黏膜损伤；有无棉、毛等纤维异物附着", "GA/T 150—2019 5.3"),
        ("颈部/四肢", "掐痕、指甲划痕的位置和形态", "GA/T 170—2019 隐蔽部位检验要求"),
        ("四肢", "指（趾）甲床紫绀程度", "GA/T 150—2019 5.2"),
    ],
}

BODY_ITEMS = {code: BASE_BODY + EXTRA_BODY[code] for code in EXTRA_BODY}

SCENE_SPECIFIC_TEXT = {
    "FALL": {
        "scene_record_extra":
            "一、起坠点勘验\n"
            "蹬踏痕/指纹/擦蹭痕：______\n"
            "窗台/栏杆/可踏踏面状态：______\n"
            "垂直高度：______m\n\n"
            "二、坠落空间勘验\n"
            "障碍物（电线/树枝/管道/空调外机）：______\n"
            "障碍物上的毛发/血迹/衣物纤维：______\n\n"
            "三、落地点勘验\n"
            "尸体位置与起坠点垂直投影的水平位移：______m\n"
            "散落物（手表/手机/钥匙/鞋只）：______\n"
            "手表停走时间：______（与报案/发现时间比对：______）",
        "body_statement_extra":
            "损伤分布：偏于一侧 / 双侧对称 / 无法判断\n"
            "损伤能否用一次外力解释：能 / 否 / 无法判断\n"
            "外轻内重（体表轻、内部重）：是 / 否 / 无法判断\n"
            "衣着崩裂/腰带断裂：位置______，方向______，与受力方向关系______\n"
            "骨折触扣：四肢______ 骨盆______ 脊柱______ 肋骨______\n"
            "坠落高度与损伤严重程度是否相符：是 / 否 / 无法判断",
    },
    "HANGING": {
        "scene_record_extra":
            "一、悬挂点与绳结\n"
            "悬挂点高度：______\n"
            "绳结类型/系法/原位状态：______\n"
            "绳结是否已原位拍照固定：是 / 否\n\n"
            "二、索沟与绳索对应关系\n"
            "绳索走向：______  绕颈圈数：______\n"
            "索沟花纹样印痕是否与绳索表面纹理吻合：是 / 否 / 无法判断\n"
            "索沟提空位置：______\n\n"
            "三、冷藏后复查提示\n"
            "是否已在冷藏数小时后对索沟再次检验：是 / 否 / 待安排",
        "body_statement_extra":
            "索沟位置与走向：______\n"
            "提空及其位置：______\n"
            "索沟数目及相互位置关系：______\n"
            "索沟宽度/长度/颜色/深浅差异：______\n"
            "花纹样印痕：有 / 无 / 无法辨认\n"
            "索沟边缘出血点/水疱/表皮剥脱：______\n"
            "扼痕（索沟以外）：位置______  形态______\n"
            "缢吊距离：指尖至足跟______  索沟至足跟______  索沟至坐骨结节______",
    },
    "DROWNING": {
        "scene_record_extra":
            "一、入水点勘验\n"
            "沿岸滑痕/足迹/遗留物：______\n"
            "水流方向/水深/障碍物：______\n\n"
            "二、硅藻检验衔接\n"
            "硅藻检验取材部位：肺 / 肝 / 肾 / 骨髓 / 牙髓 / 其他______\n"
            "水样提取：是 / 否（提取地点：______）",
        "body_statement_extra":
            "口鼻腔泡沫：颜色______  性状______  量______  按压胸腹是否再现______\n"
            "手中异物：种类______  数量______  嵌顿位置______\n"
            "指甲缝泥沙嵌入：有 / 无\n"
            "手足鹅皮样改变范围：______\n"
            "体表损伤与水中障碍物鉴别：______\n"
            "损伤周围生活反应：有 / 无 / 无法判断",
    },
    "INJURY": {
        "scene_record_extra":
            "一、血迹分布\n"
            "喷溅：位置______  方向______  范围______\n"
            "流注：位置______  方向______\n"
            "滴落：位置______  范围______\n"
            "擦拭：位置______  方向______\n"
            "血泊：位置______  估计量______\n\n"
            "二、致伤物关联物证\n"
            "现场发现的可能致伤物：______  位置______",
        "body_statement_extra":
            "逐处损伤记录（每处一行）：\n"
            "损伤1：部位______  类型（擦/挫/创/骨折）______  大小______  方向______  "
            "生活反应______  衣着对应破损______  备注______\n"
            "损伤2：部位______  类型______  大小______  方向______  生活反应______  衣着对应破损______\n"
            "损伤3：部位______  类型______  大小______  方向______  生活反应______  衣着对应破损______\n"
            "（如有更多损伤，续行记录）\n\n"
            "擦伤方向/形状：______\n"
            "挫伤颜色与深度估计：______\n"
            "多个创的位置关系：平行 / 贯通 / 其他______\n"
            "骨折触扣：______\n"
            "防卫伤：部位______  类型______",
    },
    "SUDDEN": {
        "scene_record_extra":
            "一、场所状态\n"
            "物品摆放/有无翻动或清理痕迹：______\n\n"
            "二、病史与药物\n"
            "现场发现的药物/病历/注射器：______",
        "body_statement_extra":
            "尸斑/尸僵分布与现场原始体位是否吻合：是 / 否 / 无法判断\n\n"
            "隐蔽部位针眼排查：\n"
            "腋窝：左______  右______\n"
            "肘窝：左______  右______\n"
            "腕部/手背：左______  右______\n"
            "足背：左______  右______\n"
            "腹股沟：左______  右______\n"
            "针眼周围有无出血/水肿：______\n"
            "无法查实的针眼是否已提取皮肤及皮下组织：是 / 否 / 不适用\n\n"
            "口鼻捂压痕/苍白区：______\n"
            "口鼻周围纤维异物附着：有 / 无\n"
            "掐痕/指甲划痕：______\n"
            "指（趾）甲床紫绀：______",
    },
}


# ==================== 应用逻辑 ====================

def resolve_code(value):
    if value is None:
        return SCENE_TYPES[0][0]
    v = str(value)
    for c, n, _ in SCENE_TYPES:
        if c == v:
            return c
    for c, n, _ in SCENE_TYPES:
        if n == v:
            return c
    return SCENE_TYPES[0][0]


def main(page: ft.Page):
    page.title = "非正常死亡现勘辅助"
    page.padding = 16

    import os

try:
    data_dir = Path(os.getenv("FLET_APP_STORAGE_DATA"))
except Exception:
    # 开发模式 (flet run) 下的回退路径，不影响 Android APK
    data_dir = Path.home() / ".forensic_app"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "forensic.db"
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.execute("CREATE TABLE IF NOT EXISTS photos (item TEXT, path TEXT, ts TEXT)")
    conn.commit()

    state = {
        "scene_code": SCENE_TYPES[0][0],
        "photo_checks": {},
        "photo_files": {},
        "qc_checks": {},
        "body_checks": {},
        "body_notes": {},
    }

    camera_available = False
    camera = None
    try:
        plat = str(getattr(page, "platform", "")).lower()
        if "android" in plat or "ios" in plat:
            from flet_camera import Camera
            camera = Camera(expand=True)
            camera_available = True
    except Exception:
        camera_available = False

    file_picker = ft.FilePicker()
    for attr in ("services", "overlay"):
        try:
            getattr(page, attr).append(file_picker)
            break
        except Exception:
            continue

    def notify(msg: str, error: bool = False):
        sb = ft.SnackBar(ft.Text(msg),
                         bgcolor=(ft.Colors.RED_400 if error else None))
        try:
            page.show_dialog(sb)
        except Exception:
            try:
                page.snack_bar = sb
                sb.open = True
                page.update()
            except Exception:
                print(f"[通知] {msg}")

    def save_photo_bytes(content: bytes, label: str) -> str:
        fn = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
        p = data_dir / fn
        p.write_bytes(content)
        conn.execute("INSERT INTO photos VALUES (?,?,?)",
                     (label, str(p), datetime.now().isoformat()))
        conn.commit()
        return str(p)

    def scene_name_of(code: str) -> str:
        for c, n, _ in SCENE_TYPES:
            if c == code:
                return n
        return code

    scene_dropdown = ft.Dropdown(
        label="现场类型",
        options=[ft.DropdownOption(key=code, text=name) for code, name, _ in SCENE_TYPES],
        value=SCENE_TYPES[0][0],
    )
    guidance = ft.Text(SCENE_TYPES[0][2], size=12)

    photo_col = ft.Column(spacing=6)
    qc_col = ft.Column(spacing=6)
    body_col = ft.Column(spacing=6)

    cause_input = ft.TextField(label="死因初判", multiline=True, min_lines=3)
    manner_dd = ft.Dropdown(
        label="死亡方式初步意见",
        options=[ft.DropdownOption(key=t, text=t) for t in
                 ["待查（依据现有信息不能确定）", "自杀", "他杀", "意外", "自然死亡"]],
        value="待查（依据现有信息不能确定）",
    )

    def rebuild_photo():
        photo_col.controls.clear()
        code = state["scene_code"]
        for level, item, req in PHOTO_ITEMS.get(code, []):
            key = (code, level, item)
            files = state["photo_files"].get(key, [])
            count = len(files)

            def on_check(e, k=key):
                state["photo_checks"][k] = e.control.value

            def make_take(k=key, it=item):
                return lambda e: page.run_task(take_photo, k, it)

            row = ft.Row([
                ft.Checkbox(
                    label=f"【{level}】{item}",
                    value=state["photo_checks"].get(key, False),
                    on_change=on_check,
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.CAMERA_ALT,
                    tooltip="拍照/选择照片（可多张）",
                    on_click=make_take(),
                ),
                ft.Text(f"已拍 {count} 张",
                        size=10,
                        color=(ft.Colors.GREEN_700 if count > 0 else ft.Colors.GREY_600)),
            ])
            photo_col.controls.append(row)
            photo_col.controls.append(
                ft.Text(f"    {req}", size=10, color=ft.Colors.GREY_600)
            )

    def rebuild_qc():
        qc_col.controls.clear()
        state["qc_checks"].clear()
        rules = QC_RULES.get(state["scene_code"], []) + QC_RULES["GENERAL"]
        for cat, cond, prompt, sev in rules:
            icon = {"阻断": "🚫", "警告": "⚠️", "提示": "ℹ️"}.get(sev, "•")
            cb = ft.Checkbox(label=f"{icon} [{cat}] {cond}", value=False)
            state["qc_checks"][(cat, cond)] = (sev, cb)
            qc_col.controls.append(cb)
            qc_col.controls.append(ft.Text(prompt, size=10, color=ft.Colors.GREY_700))

    def rebuild_body():
        body_col.controls.clear()
        code = state["scene_code"]
        for region, item, std in BODY_ITEMS.get(code, BASE_BODY):
            key = (code, item)

            def cb_change(e, k=key):
                state["body_checks"][k] = e.control.value

            def note_change(e, k=key):
                state["body_notes"][k] = e.control.value

            cb = ft.Checkbox(
                label=f"{region}—{item}",
                value=state["body_checks"].get(key, False),
                on_change=cb_change,
            )
            note = ft.TextField(
                hint_text="所见（正常/异常）",
                value=state["body_notes"].get(key, ""),
                on_change=note_change,
                dense=True,
            )
            body_col.controls.append(cb)
            body_col.controls.append(note)
            body_col.controls.append(ft.Text(f"    依据 {std}", size=10, color=ft.Colors.GREY_600))

    def refresh_all():
        rebuild_photo()
        rebuild_qc()
        rebuild_body()
        page.update()

    def on_scene_select(e):
        try:
            raw = None
            if e is not None and getattr(e, "control", None) is not None:
                raw = e.control.value
            if raw is None:
                raw = scene_dropdown.value
            new_code = resolve_code(raw)
            state["scene_code"] = new_code
            guidance.value = next((g for c, n, g in SCENE_TYPES if c == new_code),
                                  SCENE_TYPES[0][2])
            refresh_all()
        except Exception as ex:
            import traceback
            traceback.print_exc()
            print(f"[场景切换失败] {ex}")

    # ====== 关键修复：Flet 1.x 使用 on_select 监听选择变化 ======
    scene_dropdown.on_select = on_scene_select

    async def take_photo(key, label):
        content = None
        if camera_available and camera is not None:
            try:
                photo = await camera.take_photo()
                if photo:
                    content = photo if isinstance(photo, (bytes, bytearray)) else bytes(photo)
            except Exception as ex:
                print(f"相机失败，回退文件选择：{ex}")
        if content is None:
            try:
                files = await file_picker.pick_files(allow_multiple=True)
                if files:
                    added = 0
                    for f in files:
                        try:
                            src = Path(f.path)
                            b = src.read_bytes()
                            save_photo_bytes(b, label)
                            fn = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
                            p = data_dir / fn
                            p.write_bytes(b)
                            conn.execute("INSERT INTO photos VALUES (?,?,?)",
                                         (label, str(p), datetime.now().isoformat()))
                            conn.commit()
                            state["photo_files"].setdefault(key, []).append(str(p))
                            added += 1
                        except Exception as fe:
                            print(f"保存单张失败：{fe}")
                    if added > 0:
                        notify(f"已添加 {added} 张：{label}")
                        refresh_all()
                    return
            except Exception as ex:
                notify(f"保存失败：{ex}", error=True)
            return
        try:
            fn = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
            p = data_dir / fn
            p.write_bytes(content)
            conn.execute("INSERT INTO photos VALUES (?,?,?)",
                         (label, str(p), datetime.now().isoformat()))
            conn.commit()
            state["photo_files"].setdefault(key, []).append(str(p))
            notify(f"已添加 1 张：{label}")
            refresh_all()
        except Exception as ex:
            notify(f"保存失败：{ex}", error=True)

    def body_text() -> str:
        code = state["scene_code"]
        lines = []
        for region, item, std in BODY_ITEMS.get(code, BASE_BODY):
            if state["body_checks"].get((code, item)):
                note = state["body_notes"].get((code, item), "").strip() or "未见异常"
                lines.append(f"{region}—{item}：{note}（依据 {std}）")
        return "\n".join(lines) if lines else "（未勾选尸表检查项）"

    def blocking_unacked():
        return [sev for sev, cb in state["qc_checks"].values()
                if sev == "阻断" and not cb.value]

    def photo_summary() -> str:
        code = state["scene_code"]
        lines = []
        for level, item, _ in PHOTO_ITEMS.get(code, []):
            key = (code, level, item)
            n = len(state["photo_files"].get(key, []))
            if n > 0:
                lines.append(f"【{level}】{item}：{n} 张")
        return "\n".join(lines) if lines else "（未拍摄照片）"

    def gen_scene(e):
        if blocking_unacked():
            notify("存在未确认的阻断级规则，无法生成文书。", error=True)
            return
        code = state["scene_code"]
        specific = SCENE_SPECIFIC_TEXT.get(code, {})
        out = data_dir / f"{scene_name_of(code)}_现场勘验笔录.txt"
        content = (
            f"现场勘验笔录\n"
            f"时间：{datetime.now()}\n"
            f"现场类型：{scene_name_of(code)}\n\n"
            f"{specific.get('scene_record_extra', '')}\n\n"
            f"三、拍照情况\n{photo_summary()}\n\n"
            f"四、尸表检验情况\n{body_text()}\n"
        )
        out.write_text(content, encoding="utf-8")
        notify(f"已生成：{out}")

    def gen_body(e):
        if blocking_unacked():
            notify("存在未确认的阻断级规则，无法生成文书。", error=True)
            return
        code = state["scene_code"]
        specific = SCENE_SPECIFIC_TEXT.get(code, {})
        m = manner_dd.value or ""
        if m.startswith("待查"):
            manner_text = (
                "根据现有尸表检查信息，死亡方式尚不能确定。"
                "建议结合尸体解剖、毒物检验、监控视频及案情调查进一步综合判断。"
            )
        else:
            manner_text = (
                f"初步倾向于{m}。该意见基于现有信息，"
                "最终结论应以全面尸体检验和综合调查为准。"
            )
        out = data_dir / f"{scene_name_of(code)}_尸表情况说明.txt"
        content = (
            f"尸表情况说明\n"
            f"时间：{datetime.now()}\n"
            f"案件类型：{scene_name_of(code)}\n\n"
            f"一、尸表检查所见\n{body_text()}\n\n"
            f"二、场景专项记录\n{specific.get('body_statement_extra', '')}\n\n"
            f"三、拍照情况\n{photo_summary()}\n\n"
            f"四、死因分析\n{cause_input.value or '（待分析）'}\n\n"
            f"五、死亡方式判断\n{manner_text}\n"
        )
        out.write_text(content, encoding="utf-8")
        notify(f"已生成：{out}")

    tabs = ft.Tabs(
        selected_index=0,
        length=3,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(tabs=[
                    ft.Tab(label="拍照指导"),
                    ft.Tab(label="质量把关"),
                    ft.Tab(label="尸表与文书"),
                ]),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        ft.Column([photo_col], scroll=ft.ScrollMode.AUTO),
                        ft.Column([qc_col], scroll=ft.ScrollMode.AUTO),
                        ft.Column([
                            body_col,
                            ft.Divider(),
                            cause_input,
                            manner_dd,
                            ft.Row([
                                ft.Button(content="生成现场勘验笔录", on_click=gen_scene),
                                ft.Button(content="生成尸表情况说明", on_click=gen_body),
                            ]),
                        ], scroll=ft.ScrollMode.AUTO),
                    ],
                ),
            ],
        ),
    )

    page.add(scene_dropdown, guidance, ft.Divider(), tabs)

    refresh_all()


if __name__ == "__main__":
    ft.run(main)
