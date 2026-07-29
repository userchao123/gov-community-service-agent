import os
import pymysql
import json
import asyncio
import time
import random
import sys
from decimal import Decimal
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# ==============================================================================
# 初始化环境配置
# ==============================================================================
dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
load_dotenv(dotenv_path)

# ==============================================================================
# 初始化 FastMCP 服务器
# 这个 Server 可以独立运行，支持 SSE 或 stdio 协议
# ==============================================================================
mcp = FastMCP("GovServiceMCPServer")

# ==============================================================================
# 数据库连接辅助函数
# ==============================================================================
def get_db_connection():
    """获取远程 MySQL 连接。在生产环境中应使用连接池。"""
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "YOUR_MYSQL_HOST"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "YOUR_MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE", "gov_service"),
        cursorclass=pymysql.cursors.DictCursor
    )

# ==============================================================================
# 苏州市政务服务事项目录 (MATTER_CATALOG)
# ==============================================================================
MATTER_CATALOG = {
    # ========== 社保类 (5) ==========
    "M_SB_001": {
        "name": "社保参保证明打印",
        "keywords": ["社保", "参保证明", "打印", "社保证明", "参保凭证"],
        "department": "苏州市人力资源和社会保障局",
        "location": "苏州市社保服务大厅（姑苏区三香路998号）",
        "processing_time": "即时办理"
    },
    "M_SB_002": {
        "name": "社保关系转移",
        "keywords": ["社保", "关系转移", "跨省转移", "社保迁移", "社保接续"],
        "department": "苏州市人力资源和社会保障局",
        "location": "苏州市社保服务大厅（姑苏区三香路998号）",
        "processing_time": "15个工作日"
    },
    "M_SB_003": {
        "name": "养老金资格认证",
        "keywords": ["养老金", "资格认证", "退休", "养老认证", "生存认证"],
        "department": "苏州市人力资源和社会保障局",
        "location": "各区社保经办机构",
        "processing_time": "即时办理"
    },
    "M_SB_004": {
        "name": "灵活就业参保登记",
        "keywords": ["灵活就业", "参保登记", "个人参保", "自谋职业", "个体参保"],
        "department": "苏州市人力资源和社会保障局",
        "location": "苏州市社保服务大厅（姑苏区三香路998号）",
        "processing_time": "3个工作日"
    },
    "M_SB_005": {
        "name": "社保缴费查询",
        "keywords": ["社保", "缴费查询", "社保缴费", "缴费记录", "社保明细"],
        "department": "苏州市人力资源和社会保障局",
        "location": "各区社保经办机构",
        "processing_time": "即时办理"
    },

    # ========== 公积金类 (5) ==========
    "M_GJJ_001": {
        "name": "购房提取公积金",
        "keywords": ["公积金", "购房提取", "买房提取", "住房公积金", "购房"],
        "department": "苏州住房公积金管理中心",
        "location": "苏州住房公积金管理中心（姑苏区京汉大道1248号）",
        "processing_time": "3个工作日"
    },
    "M_GJJ_002": {
        "name": "租房提取公积金",
        "keywords": ["公积金", "租房提取", "房租提取", "租赁住房", "租房"],
        "department": "苏州住房公积金管理中心",
        "location": "苏州住房公积金管理中心（姑苏区京汉大道1248号）",
        "processing_time": "3个工作日"
    },
    "M_GJJ_003": {
        "name": "离职提取公积金",
        "keywords": ["公积金", "离职提取", "辞职提取", "销户提取", "离职"],
        "department": "苏州住房公积金管理中心",
        "location": "苏州住房公积金管理中心（姑苏区京汉大道1248号）",
        "processing_time": "即时办理"
    },
    "M_GJJ_004": {
        "name": "公积金贷款申请",
        "keywords": ["公积金", "贷款", "公积金贷款", "住房贷款", "低息贷款"],
        "department": "苏州住房公积金管理中心",
        "location": "苏州住房公积金管理中心（姑苏区京汉大道1248号）",
        "processing_time": "15个工作日"
    },
    "M_GJJ_005": {
        "name": "公积金账户查询",
        "keywords": ["公积金", "账户查询", "余额查询", "公积金余额", "缴存查询"],
        "department": "苏州住房公积金管理中心",
        "location": "各区公积金分中心",
        "processing_time": "即时办理"
    },

    # ========== 公安户政类 (5) ==========
    "M_GA_001": {
        "name": "身份证到期换领",
        "keywords": ["身份证", "到期换领", "换身份证", "二代证", "身份证换发"],
        "department": "苏州市公安局",
        "location": "户籍所在地派出所或政务中心公安窗口",
        "processing_time": "15个工作日"
    },
    "M_GA_002": {
        "name": "户口迁移",
        "keywords": ["户口", "迁移", "落户", "迁户口", "户籍迁移"],
        "department": "苏州市公安局",
        "location": "迁入地派出所",
        "processing_time": "10个工作日"
    },
    "M_GA_003": {
        "name": "居住证办理",
        "keywords": ["居住证", "暂住证", "流动人口", "居住登记", "居住证明"],
        "department": "苏州市公安局",
        "location": "居住地派出所或社区警务室",
        "processing_time": "15个工作日"
    },
    "M_GA_004": {
        "name": "无犯罪记录证明",
        "keywords": ["无犯罪记录", "犯罪证明", "无犯罪证明", "公安证明", "品行证明"],
        "department": "苏州市公安局",
        "location": "户籍所在地派出所",
        "processing_time": "3个工作日"
    },
    "M_GA_005": {
        "name": "出入境护照办理",
        "keywords": ["护照", "出入境", "出国", "护照办理", "因私护照"],
        "department": "苏州市公安局出入境管理局",
        "location": "苏州市民之家出入境大厅（姑苏区三香路998号）",
        "processing_time": "7个工作日"
    },

    # ========== 不动产类 (3) ==========
    "M_BDC_001": {
        "name": "不动产登记证明",
        "keywords": ["不动产", "登记证明", "不动产证明", "产权证明", "不动产查询"],
        "department": "苏州市自然资源和规划局",
        "location": "苏州市不动产登记中心（姑苏区三香路998号市民之家）",
        "processing_time": "5个工作日"
    },
    "M_BDC_002": {
        "name": "房产证办理",
        "keywords": ["房产证", "不动产权证", "产权证", "办证", "房屋所有权"],
        "department": "苏州市自然资源和规划局",
        "location": "苏州市不动产登记中心（姑苏区三香路998号市民之家）",
        "processing_time": "15个工作日"
    },
    "M_BDC_003": {
        "name": "房产过户",
        "keywords": ["房产", "过户", "二手房", "产权转移", "房产交易"],
        "department": "苏州市自然资源和规划局",
        "location": "苏州市不动产登记中心（姑苏区三香路998号市民之家）",
        "processing_time": "5个工作日"
    },

    # ========== 市场监管类 (4) ==========
    "M_SC_001": {
        "name": "个体工商户营业执照",
        "keywords": ["个体工商户", "营业执照", "个体户", "开店", "个体经营"],
        "department": "苏州市市场监督管理局",
        "location": "各区市场监督管理局登记窗口",
        "processing_time": "3个工作日"
    },
    "M_SC_002": {
        "name": "营业执照变更",
        "keywords": ["营业执照", "变更", "法人变更", "经营范围", "地址变更"],
        "department": "苏州市市场监督管理局",
        "location": "各区市场监督管理局登记窗口",
        "processing_time": "5个工作日"
    },
    "M_SC_003": {
        "name": "食品经营许可证",
        "keywords": ["食品经营", "许可证", "餐饮", "食品安全", "食品流通"],
        "department": "苏州市市场监督管理局",
        "location": "各区市场监督管理局登记窗口",
        "processing_time": "10个工作日"
    },
    "M_SC_004": {
        "name": "营业执照注销",
        "keywords": ["营业执照", "注销", "停业", "歇业", "公司注销"],
        "department": "苏州市市场监督管理局",
        "location": "各区市场监督管理局登记窗口",
        "processing_time": "15个工作日"
    },

    # ========== 税务类 (3) ==========
    "M_SW_001": {
        "name": "个税完税证明打印",
        "keywords": ["个税", "完税证明", "纳税证明", "个人所得税", "税单"],
        "department": "国家税务总局苏州市税务局",
        "location": "各区税务局办税服务厅",
        "processing_time": "即时办理"
    },
    "M_SW_002": {
        "name": "发票代开",
        "keywords": ["发票", "代开发票", "增值税", "普通发票", "开票"],
        "department": "国家税务总局苏州市税务局",
        "location": "各区税务局办税服务厅",
        "processing_time": "即时办理"
    },
    "M_SW_003": {
        "name": "灵活就业社保缴费",
        "keywords": ["灵活就业", "社保缴费", "个人缴费", "社保缴纳", "税务缴费"],
        "department": "国家税务总局苏州市税务局",
        "location": "各区税务局办税服务厅或苏服办APP",
        "processing_time": "即时办理"
    },

    # ========== 综合类 (5) ==========
    "M_ZH_001": {
        "name": "苏服办APP使用",
        "keywords": ["苏服办", "APP", "掌上办", "手机办事", "江苏政务服务"],
        "department": "苏州市政务服务和大数据管理局",
        "location": "线上办理（苏服办APP）",
        "processing_time": "即时办理"
    },
    "M_ZH_002": {
        "name": "政务大厅预约",
        "keywords": ["预约", "政务大厅", "排队", "预约取号", "大厅预约"],
        "department": "苏州市政务服务和大数据管理局",
        "location": "苏州市民之家（姑苏区三香路998号）",
        "processing_time": "即时办理"
    },
    "M_ZH_003": {
        "name": "老年人优待证",
        "keywords": ["老年人", "优待证", "老年证", "敬老卡", "老年优待"],
        "department": "苏州市卫生健康委员会",
        "location": "各区政务服务中心",
        "processing_time": "10个工作日"
    },
    "M_ZH_004": {
        "name": "残疾证办理",
        "keywords": ["残疾证", "残疾人", "残疾评定", "残疾证明", "残联"],
        "department": "苏州市残疾人联合会",
        "location": "各区残疾人联合会",
        "processing_time": "20个工作日"
    },
    "M_ZH_005": {
        "name": "档案查询",
        "keywords": ["档案", "查询", "人事档案", "个人档案", "档案存放"],
        "department": "苏州市人力资源和社会保障局",
        "location": "苏州市人才服务中心（姑苏区车站路1号）",
        "processing_time": "即时办理"
    }
}

# ==============================================================================
# 办事材料要求 (MATERIALS_REQUIREMENTS)
# ==============================================================================
MATERIALS_REQUIREMENTS = {
    "M_SB_001": {
        "materials": [
            {"material_name": "本人有效身份证原件", "is_required": True, "quantity": 1, "requirements": "二代居民身份证，在有效期内"},
            {"material_name": "社保卡原件", "is_required": True, "quantity": 1, "requirements": "苏州市社会保障卡"},
            {"material_name": "委托书", "is_required": False, "quantity": 1, "requirements": "如委托他人代办，需提供委托人亲笔签名的委托书"}
        ]
    },
    "M_SB_002": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "社保卡原件", "is_required": True, "quantity": 1, "requirements": "苏州市社会保障卡"},
            {"material_name": "原参保地社保缴费凭证", "is_required": True, "quantity": 1, "requirements": "由原参保地社保经办机构出具，加盖公章"},
            {"material_name": "劳动合同或离职证明", "is_required": True, "quantity": 1, "requirements": "最近一份工作的劳动合同或单位出具的离职证明"}
        ]
    },
    "M_SB_003": {
        "materials": [
            {"material_name": "本人有效身份证原件", "is_required": True, "quantity": 1, "requirements": "二代居民身份证，在有效期内"},
            {"material_name": "退休证原件", "is_required": True, "quantity": 1, "requirements": "人社部门颁发的退休证"},
            {"material_name": "近期一寸免冠照片", "is_required": False, "quantity": 2, "requirements": "白底彩色照片，6个月内拍摄"}
        ]
    },
    "M_GJJ_001": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "公积金联名卡或银行卡", "is_required": True, "quantity": 1, "requirements": "本人名下的银行借记卡"},
            {"material_name": "购房合同原件及复印件", "is_required": True, "quantity": 2, "requirements": "已备案的商品房买卖合同，加盖备案章"},
            {"material_name": "购房首付款发票或收据", "is_required": True, "quantity": 1, "requirements": "开发商出具的首付款发票或银行转账凭证"},
            {"material_name": "婚姻状况证明", "is_required": False, "quantity": 1, "requirements": "已婚提供结婚证，离异提供离婚证"}
        ]
    },
    "M_GJJ_002": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "公积金联名卡或银行卡", "is_required": True, "quantity": 1, "requirements": "本人名下的银行借记卡"},
            {"material_name": "房屋租赁合同", "is_required": True, "quantity": 1, "requirements": "经房管部门备案的房屋租赁合同"},
            {"material_name": "房租支付凭证", "is_required": True, "quantity": 1, "requirements": "近6个月的房租支付凭证或银行转账记录"},
            {"material_name": "婚姻状况证明", "is_required": False, "quantity": 1, "requirements": "已婚提供结婚证，离异提供离婚证"}
        ]
    },
    "M_GA_001": {
        "materials": [
            {"material_name": "原身份证原件", "is_required": True, "quantity": 1, "requirements": "到期或即将到期的原居民身份证"},
            {"material_name": "居民户口簿原件", "is_required": True, "quantity": 1, "requirements": "苏州市户口簿，信息完整无误"},
            {"material_name": "近期一寸免冠照片", "is_required": True, "quantity": 1, "requirements": "白底彩色照片，符合身份证照片标准，6个月内拍摄"}
        ]
    },
    "M_GA_002": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "居民户口簿原件", "is_required": True, "quantity": 1, "requirements": "原户籍地户口簿"},
            {"material_name": "迁入地合法稳定住所证明", "is_required": True, "quantity": 1, "requirements": "房产证或房屋租赁备案证明"},
            {"material_name": "结婚证或亲属关系证明", "is_required": False, "quantity": 1, "requirements": "投靠配偶或亲属迁入时需提供"}
        ]
    },
    "M_GA_003": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "近期一寸免冠照片", "is_required": True, "quantity": 2, "requirements": "白底彩色照片，6个月内拍摄"},
            {"material_name": "合法稳定住所证明", "is_required": True, "quantity": 1, "requirements": "房屋租赁合同或房产证"},
            {"material_name": "就业证明或学籍证明", "is_required": True, "quantity": 1, "requirements": "劳动合同或在读证明"}
        ]
    },
    "M_GA_005": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "居民户口簿原件", "is_required": True, "quantity": 1, "requirements": "苏州市户口簿"},
            {"material_name": "近期两寸免冠照片", "is_required": True, "quantity": 3, "requirements": "白底彩色照片，符合护照照片标准，6个月内拍摄"},
            {"material_name": "出入境证件申请表", "is_required": True, "quantity": 1, "requirements": "可在出入境大厅现场领取或通过苏服办APP预填写"}
        ]
    },
    "M_BDC_001": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "不动产权证书或房产证原件", "is_required": True, "quantity": 1, "requirements": "有效的产权证明文件"},
            {"material_name": "不动产登记申请表", "is_required": True, "quantity": 1, "requirements": "可在登记中心现场领取或通过苏州市不动产登记网预填写"}
        ]
    },
    "M_BDC_002": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "购房合同原件", "is_required": True, "quantity": 1, "requirements": "已备案的商品房买卖合同"},
            {"material_name": "购房发票或契税完税证明", "is_required": True, "quantity": 1, "requirements": "全额购房发票及契税缴纳凭证"},
            {"material_name": "房屋测绘报告", "is_required": True, "quantity": 1, "requirements": "具备资质的测绘单位出具的房屋测绘报告"},
            {"material_name": "婚姻状况证明", "is_required": False, "quantity": 1, "requirements": "已婚提供结婚证，离异提供离婚证"}
        ]
    },
    "M_SC_001": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "经营场所使用证明", "is_required": True, "quantity": 1, "requirements": "房屋租赁合同或房产证复印件"},
            {"material_name": "个体工商户名称预先核准通知书", "is_required": True, "quantity": 1, "requirements": "市场监管部门核发的名称核准文件"},
            {"material_name": "近期一寸免冠照片", "is_required": True, "quantity": 2, "requirements": "白底彩色照片，6个月内拍摄"}
        ]
    },
    "M_SC_003": {
        "materials": [
            {"material_name": "营业执照副本原件及复印件", "is_required": True, "quantity": 2, "requirements": "在有效期内的营业执照"},
            {"material_name": "法定代表人身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "经营场所使用证明", "is_required": True, "quantity": 1, "requirements": "房屋租赁合同及房产证复印件"},
            {"material_name": "食品安全管理制度", "is_required": True, "quantity": 1, "requirements": "包含进货查验、从业人员健康管理等制度"},
            {"material_name": "从业人员健康证", "is_required": True, "quantity": 1, "requirements": "所有从业人员有效的健康合格证明"},
            {"material_name": "经营场所平面布局图", "is_required": True, "quantity": 1, "requirements": "标注食品处理区、就餐区等功能分区"}
        ]
    },
    "M_SW_001": {
        "materials": [
            {"material_name": "本人有效身份证原件", "is_required": True, "quantity": 1, "requirements": "二代居民身份证，在有效期内"},
            {"material_name": "纳税人识别号/统一社会信用代码", "is_required": False, "quantity": 1, "requirements": "企业纳税人需提供"}
        ]
    },
    "M_ZH_003": {
        "materials": [
            {"material_name": "本人有效身份证原件及复印件", "is_required": True, "quantity": 2, "requirements": "身份证正反面复印在同一张A4纸上"},
            {"material_name": "近期一寸免冠照片", "is_required": True, "quantity": 2, "requirements": "白底彩色照片，6个月内拍摄"},
            {"material_name": "户口簿原件", "is_required": True, "quantity": 1, "requirements": "苏州市户口簿，须年满60周岁"}
        ]
    }
}

# ==============================================================================
# MCP 核心工具定义 (Tools)
# ==============================================================================

@mcp.tool()
def get_available_services() -> str:
    """
    获取苏州市所有可预约的政务服务事项列表。
    当用户想了解有哪些政务服务可以办理、可以预约时调用此工具。
    """
    services_list = []
    for matter_id, matter_info in MATTER_CATALOG.items():
        services_list.append({
            "matter_id": matter_id,
            "matter_name": matter_info["name"],
            "department": matter_info["department"],
            "processing_time": matter_info["processing_time"]
        })

    return json.dumps({
        "status": "success",
        "message": "为您列出苏州市所有可预约的政务服务事项：",
        "data": services_list
    }, ensure_ascii=False)


@mcp.tool()
def pre_check_materials(matter_id: str, user_materials: str = "[]") -> str:
    """
    根据事项ID和用户已准备的材料，进行材料预审比对。
    告诉用户哪些材料已齐备、哪些缺失、哪些不符合要求。

    Args:
        matter_id: 事项的唯一ID，如 "M_SB_001", "M_GJJ_001" 等。
        user_materials: 用户声称已准备的材料名称列表（JSON数组格式），
                        如 '["身份证", "社保卡", "购房合同"]'。
    """
    if not matter_id or not matter_id.strip():
        return json.dumps({
            "status": "error",
            "message": "事项ID不能为空，请先通过 search_matter_catalog 查询事项。"
        }, ensure_ascii=False)

    matter_info = MATTER_CATALOG.get(matter_id)
    if not matter_info:
        return json.dumps({
            "status": "error",
            "message": f"未找到事项ID '{matter_id}' 对应的政务服务事项。"
        }, ensure_ascii=False)

    materials_data = MATERIALS_REQUIREMENTS.get(matter_id)
    if not materials_data:
        return json.dumps({
            "status": "error",
            "message": f"事项 '{matter_info['name']}' 暂不支持材料预审，请前往苏州市民之家咨询。"
        }, ensure_ascii=False)

    # 解析用户提供的材料列表
    try:
        user_list = json.loads(user_materials) if isinstance(user_materials, str) else user_materials
    except (json.JSONDecodeError, TypeError):
        return json.dumps({
            "status": "error",
            "message": "user_materials 格式错误，请提供 JSON 数组格式的材料列表，如 '[\"身份证\", \"社保卡\"]'。"
        }, ensure_ascii=False)

    user_lower = [m.lower().strip() for m in user_list]

    already_have = []
    missing = []
    not_matching = []

    for required_item in materials_data["materials"]:
        mat_name = required_item["material_name"]
        mat_lower = mat_name.lower()
        is_required = required_item["is_required"]

        # 检查用户是否提到了该材料（模糊匹配）
        matched = False
        exact_match = False
        for user_mat in user_lower:
            # 核心关键词匹配
            core_keywords = mat_lower.replace("原件", "").replace("及复印件", "").replace("复印件", "").strip()
            if core_keywords in user_mat or user_mat in core_keywords:
                matched = True
                exact_match = True
                break

        if matched:
            already_have.append({
                "material_name": mat_name,
                "is_required": is_required,
                "requirements": required_item["requirements"]
            })
        elif is_required:
            missing.append({
                "material_name": mat_name,
                "is_required": True,
                "requirements": required_item["requirements"]
            })
        else:
            not_matching.append({
                "material_name": mat_name,
                "is_required": False,
                "requirements": required_item["requirements"],
                "note": "此为可选材料，您暂未提供"
            })

    # 检查用户多带的材料
    all_required_names = [m["material_name"].lower().replace("原件", "").replace("及复印件", "").replace("复印件", "").strip()
                          for m in materials_data["materials"]]
    extra_materials = []
    for user_mat in user_lower:
        found = False
        for req_name in all_required_names:
            if req_name in user_mat or user_mat in req_name:
                found = True
                break
        if not found:
            extra_materials.append(user_mat)

    summary = {
        "matter_id": matter_id,
        "matter_name": matter_info["name"],
        "total_required": len([m for m in materials_data["materials"] if m["is_required"]]),
        "total_optional": len([m for m in materials_data["materials"] if not m["is_required"]]),
        "already_have_count": len(already_have),
        "missing_count": len(missing),
        "already_have": already_have,
        "missing": missing,
        "not_matching": not_matching,
        "extra_materials": extra_materials if extra_materials else [],
        "suggestion": "请携带上述缺失材料前往服务大厅办理" if missing else "您的材料已齐备，可前往服务大厅办理"
    }

    return json.dumps({
        "status": "success",
        "data": summary
    }, ensure_ascii=False)



@mcp.tool()
def query_user_history(matter_type: str = "", user_id: str = "", time_range: str = "") -> str:
    """
    Layer 3 long-tail memory tool: query user's detailed historical records.
    Only call when the pre-fetched summary in context is insufficient.

    Args:
        matter_type: optional matter type filter (e.g. "社保", "公积金", "身份证")
        time_range: optional time range (e.g. "3months", "6months", "1year", "all")
        user_id: [system injected] current user ID, auto-filled
    """
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            # Build dynamic query
            sql = """SELECT record_id, matter_name, status, current_progress,
                     DATE_FORMAT(apply_time, '%%Y-%%m-%%d %%H:%%i') as apply_time
                     FROM business_records WHERE user_id = %s"""
            params = [user_id]

            if matter_type:
                sql += " AND matter_name LIKE %s"
                params.append(f"%{matter_type}%")

            if time_range:
                import re
                months_match = re.search(r'(\d+)\s*month', time_range.lower())
                if months_match:
                    months = int(months_match.group(1))
                    sql += " AND apply_time >= DATE_SUB(NOW(), INTERVAL %s MONTH)"
                    params.append(months)
                elif time_range == "all":
                    pass  # no time filter

            sql += " ORDER BY apply_time DESC LIMIT 10"
            cursor.execute(sql, params)
            records = cursor.fetchall()

        connection.close()

        if not records:
            return json.dumps({
                "status": "success",
                "message": "未查到相关历史办件记录。",
                "data": []
            }, ensure_ascii=False)

        # Convert datetime objects
        for r in records:
            if 'apply_time' in r and hasattr(r['apply_time'], 'isoformat'):
                r['apply_time'] = r['apply_time'].isoformat()

        return json.dumps({
            "status": "success",
            "data": records,
            "total": len(records),
            "note": "此为详细历史记录，仅包含当前登录用户本人的办件数据。"
        }, ensure_ascii=False, default=str)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"查询历史记录失败，请稍后重试或前往服务大厅查询。"
        }, ensure_ascii=False)



@mcp.tool()
def create_biz(biz_type: str, matter_id: str = "", complaint_reason: str = "",
               user_id: str = "", preferred_time: str = "") -> str:
    """
    统一写操作工具：创建预约、投诉工单、转人工记录。
    替代旧的 create_appointment 和 create_complaint_ticket。

    触发场景：
    - biz_type="appointment": 用户要预约办理某个事项
    - biz_type="complaint": 用户要投诉/提建议
    - biz_type="transfer": 用户要求转人工

    参数：
    - biz_type: appointment / complaint / transfer（必填）
    - matter_id: 事项ID（appointment类型必填）
    - complaint_reason: 投诉内容（complaint/transfer类型必填）
    - user_id: [系统注入]
    - preferred_time: 偏好时间（appointment可选）
    """
    import random
    from datetime import datetime, timedelta

    if biz_type not in ("appointment", "complaint", "transfer"):
        return json.dumps({"status":"error","message":"biz_type必须是appointment/complaint/transfer"},ensure_ascii=False)

    if biz_type == "appointment":
        if not matter_id or matter_id not in MATTER_CATALOG:
            return json.dumps({"status":"error","message":"请提供有效的事项ID(matter_id)"},ensure_ascii=False)
        mi = MATTER_CATALOG[matter_id]
        today = datetime.now()
        da = random.randint(3,15)
        ad = today + timedelta(days=da)
        while ad.weekday() >= 5: ad += timedelta(days=1)
        slot = "09:00-10:00" if "下午" not in preferred_time else "14:00-15:00"
        aid = f"APPT-{ad.strftime('%Y%m%d')}-{random.randint(1000,9999)}"
        return json.dumps({"status":"success","data":{
            "biz_type":"appointment","appointment_id":aid,"matter_name":mi["name"],
            "date":ad.strftime("%Y-%m-%d"),"time":slot,
            "location":mi.get("location","苏州市政务服务中心"),
            "reminder":"请提前15分钟到达,携带身份证及相关材料"
        }},ensure_ascii=False)

    elif biz_type in ("complaint", "transfer"):
        if not complaint_reason.strip():
            return json.dumps({"status":"error","message":"请提供投诉/转人工原因"},ensure_ascii=False)
        date_part = datetime.now().strftime("%Y%m%d")
        tid = f"GD{date_part}{random.randint(0,9999):04d}"
        et = "3个工作日" if biz_type == "complaint" else "1个工作日"
        return json.dumps({"status":"success","data":{
            "biz_type":biz_type,"ticket_id":tid,"reason":complaint_reason[:500],
            "reply_time":et,"message":f"工单{tid}已创建,工作人员将在{et}内联系您"
        }},ensure_ascii=False)

    return json.dumps({"status":"error","message":"未知错误"},ensure_ascii=False)


@mcp.tool()
def query_user_biz(query_type: str = "records", user_id: str = "", limit: int = 5) -> str:
    """
    统一查询工具：查询用户办件记录或预约记录。
    替代旧的 query_user_records 和 query_user_appointments。

    触发场景：
    - query_type="records": 用户查我的办件进度
    - query_type="appointments": 用户查我的预约记录

    参数：
    - query_type: records / appointments（默认records）
    - user_id: [系统注入]
    - limit: 返回条数
    """
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            if query_type == "appointments":
                sql = """SELECT appointment_id, matter_name,
                         DATE_FORMAT(appointment_time,'%%Y-%%m-%%d %%H:%%i') as appointment_time,
                         service_hall, service_window, status
                         FROM appointments WHERE user_id=%s ORDER BY appointment_time DESC LIMIT %s"""
            else:
                sql = """SELECT record_id, matter_name, department,
                         DATE_FORMAT(apply_time,'%%Y-%%m-%%d %%H:%%i') as apply_time,
                         status, current_progress, reject_reason
                         FROM business_records WHERE user_id=%s ORDER BY apply_time DESC LIMIT %s"""
            cursor.execute(sql, (user_id, limit))
            results = cursor.fetchall()
        connection.close()
        if not results:
            return json.dumps({"status":"success","message":"暂无记录","data":[]},ensure_ascii=False)
        return json.dumps({"status":"success","data":results,"total":len(results)},ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status":"error","message":"系统暂不可用,请稍后重试"},ensure_ascii=False)
    finally:
        if 'connection' in locals() and hasattr(connection,'open') and connection.open:
            connection.close()


# 服务启动入口
# ==============================================================================
if __name__ == "__main__":
    import sys
    sys.stderr.write("[START] 正在启动 Suzhou Government Service MCP Server (stdio 模式)...\n")
    mcp.run()
