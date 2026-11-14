"""Search beside the pipeline: provisions and changes found by keyword and by similarity.

Ranking says what is relevant to a query and nothing more. It never decides whether, which or
how anything changed; that is the published record's, and search only points at it. A result
resting on similarity alone says so. The embedder is reached only from `search/embedder.py`;
without one configured, search is keyword-only.
"""
