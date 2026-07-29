"""
Metadata pre-filtering for vector + BM25 hybrid retrieval.

Two modes:
  Mode 1 (auto): keyword-based section detection from user query — default ON
  Mode 2 (manual): explicit filter_section/filter_category/filter_matter params

Filtering executes BEFORE retrieval on both BM25 and vector paths.
Compatible — no filter params = same behavior as original unfiltered search.
"""

import os
import re
from typing import Optional

# ── Section type detection patterns ───────────────────────────────────
SECTION_KEYWORDS = {
    "materials": ["材料", "带什么", "准备什么", "提交什么", "资料", "证件", "要什么", "需要什么材料",
                   "原件", "复印件", "照片", "证明", "复印件"],
    "process": ["流程", "步骤", "怎么办理", "怎么办", "办事流程", "如何办理", "手续", "程序",
                "怎么操作", "怎样办", "办理流程", "操作步骤"],
    "location": ["地点", "在哪办", "去哪里", "窗口", "地址", "位置", "大厅", "哪个区",
                 "哪个地方", "方位", "怎么去"],
    "condition": ["条件", "资格", "要求", "能不能办", "符合什么条件", "申请条件", "办理条件",
                  "要求什么", "需要满足", "满足什么"],
    "time_limit": ["多久", "时限", "几天", "工作日", "什么时候能拿", "多长时间", "要等多久",
                   "期限", "时效", "办结"],
    "faq": ["常见问题", "FAQ", "问答", "为什么", "怎么办", "咨询", "怎么弄"],
}

CATEGORY_KEYWORDS = {
    "社保": ["社保", "养老金", "参保", "退休", "社保卡", "医保"],
    "公积金": ["公积金", "住房公积金", "住房贷款"],
    "公安户政": ["身份证", "户口", "居住证", "护照", "出入境", "无犯罪", "公安"],
    "不动产": ["房产", "不动产", "过户", "房产证", "产权"],
    "市场监管": ["营业执照", "食品经营", "企业注册", "公司", "个体户"],
    "税务": ["个税", "发票", "税务", "纳税", "完税"],
}


class MetadataFilter:
    """Build and apply metadata filters for retrieval."""

    @staticmethod
    def classify_section(query: str) -> Optional[str]:
        """Auto-detect which section a query targets. Returns None if unsure."""
        q = query.lower()
        scores = {}
        for section, keywords in SECTION_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in q)
            if score > 0:
                scores[section] = score
        if not scores:
            return None
        # Return highest-scoring section
        return max(scores, key=scores.get)

    @staticmethod
    def classify_category(query: str) -> Optional[str]:
        """Auto-detect which category a query targets. Returns None if unsure."""
        q = query.lower()
        for cat, keywords in CATEGORY_KEYWORDS.items():
            if any(kw in q for kw in keywords):
                return cat
        return None

    @classmethod
    def build_filters(
        cls,
        query: str = "",
        filter_section: Optional[str] = None,
        filter_category: Optional[str] = None,
        filter_matter: Optional[str] = None,
        auto_filter: bool = True,
    ) -> dict:
        """
        Build filter dict from auto-detection + manual params.
        Manual params override auto-detection.
        Returns empty dict if no filters applied.
        """
        filters = {}

        # Mode 2: manual params take priority
        if filter_section:
            filters["section_type"] = filter_section
        elif auto_filter and query:
            detected = cls.classify_section(query)
            if detected:
                filters["section_type"] = detected

        if filter_category:
            filters["category"] = filter_category
        elif auto_filter and query and "category" not in filters:
            detected = cls.classify_category(query)
            if detected:
                filters["category"] = detected

        if filter_matter:
            filters["matter_name"] = filter_matter

        return filters

    @classmethod
    def build_milvus_expr(cls, filters: dict) -> Optional[str]:
        """
        Convert filter dict to Milvus scalar filter expr string.
        Multiple conditions joined with ' && ' (AND logic).

        Cross-cutting docs: when a category filter is active (not "综合"),
        always OR-include "综合" category so community/cross-cutting docs
        are not excluded from the filtered search.

        Example: {"section_type": "materials", "category": "社保"}
              → '(category == "社保" || category == "综合") && section_type == "materials"'
        """
        if not filters:
            return None

        parts = []
        for field, value in filters.items():
            if field == "category" and value != "综合":
                # Expand to include cross-cutting community docs
                parts.append(f'(category == "{value}" || category == "综合")')
            elif field == "matter_name":
                parts.append(f'matter_name == "{value}"')
            else:
                parts.append(f'{field} == "{value}"')

        return " && ".join(parts) if parts else None

    @classmethod
    def filter_doc_ids(
        cls,
        doc_registry: dict,  # {doc_id: {section_type, category, matter_name, ...}}
        filters: dict,
    ) -> set:
        """
        Filter BM25 document IDs based on metadata.

        Args:
            doc_registry: {child_id: metadata_dict} mapping
            filters: dict of field→value to filter on (AND logic)

        Returns: set of doc_ids that pass all filters
        """
        if not filters:
            return set(doc_registry.keys())

        result = set(doc_registry.keys())
        for field, value in filters.items():
            if field == "category" and value != "综合":
                # Include both the target category AND 综合 (cross-cutting docs)
                matching = {
                    did for did, meta in doc_registry.items()
                    if meta.get(field) in (value, "综合")
                }
            else:
                matching = {
                    did for did, meta in doc_registry.items()
                    if meta.get(field) == value
                }
            result = result & matching
            if not result:
                break

        return result


# ── Utility: check if metadata filter is globally enabled ────────────

def is_meta_filter_enabled() -> bool:
    """Check ENABLE_METADATA_FILTER .env toggle."""
    return os.getenv("ENABLE_METADATA_FILTER", "true").lower() == "true"
