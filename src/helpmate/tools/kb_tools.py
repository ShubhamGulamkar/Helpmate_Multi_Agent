

from helpmate.tools.common import ToolSpec, ToolContext, to_json


def create_kb_tools(ctx: ToolContext) -> list[ToolSpec]:

    def search_knowledge_base(
        query: str,
        top_k: int = 5,
        current_ticket_id: str = ""
    ) -> str:
        """
        Search internal troubleshooting articles using hybrid retrieval.
        Only sufficiently relevant documents are returned.
        """

        if not query or not query.strip():
            return to_json({
                "relevant": False,
                "error": "Search query cannot be empty",
                "results": []
            })

        top_k = max(1, min(int(top_k), 10))

        try:
            retriever = ctx.get_retriever()

            search_result = retriever.search(
                query=query,
                kind="kb",
                k=top_k
            )

        except Exception as exc:
            return to_json({
                "relevant": False,
                "error": f"Knowledge retrieval failed: {exc}",
                "results": []
            })

        if not search_result.get("relevant", False):
            return to_json({
                "relevant": False,
                "query": query,
                "result_count": 0,
                "results": [],
                "message": (
                    "No sufficiently relevant knowledge-base "
                    "article was found. Do not infer a fix "
                    "from unrelated articles."
                ),
                "search_method": search_result.get(
                    "search_method",
                    "none"
                ),
                "thresholds": search_result.get("thresholds", {})
            })

        results = []

        for item in search_result.get("results", []):

            results.append({
                "source_id": item["source_id"],
                "source_type": "knowledge_base",
                "file_name": item["file_name"],
                "chunk_id": item["id"],
                "chunk_index": item["chunk_index"],
                "rank_score": item["rank_score"],
                "semantic_similarity": item["semantic_similarity"],
                "semantic_distance": item["semantic_distance"],
                "lexical_overlap": item["lexical_overlap"],
                "content": item["snippet"]
            })

        return to_json({
            "relevant": bool(results),
            "query": query,
            "result_count": len(results),
            "results": results,
            "search_method": search_result["search_method"],
            "thresholds": search_result.get("thresholds", {})
        })

    return [
        ToolSpec(
            func=search_knowledge_base,
            name="search_knowledge_base",
            description=(
                "Search internal IT troubleshooting knowledge-base "
                "articles using hybrid semantic and lexical retrieval. "
                "When investigating a ticket, pass its current_ticket_id so "
                "the retrieval trace can be attributed to that ticket. "
                "Returns only documents meeting the configured relevance "
                "thresholds. Use this to find documented troubleshooting "
                "steps, known issues, configuration guidance and "
                "recommended resolutions. Treat results as evidence "
                "only when relevant is true."
            )
        )
    ]


