"""Adapted from UI UX Pro Max core.py, copyright 2024 Next Level Builder.
MIT license in vendor/uiux-LICENSE.txt. Changed tokenization to CJK bigrams
and Latin tokens. Ranking and length normalization follow upstream.
"""

import re
from collections import defaultdict
from math import log


class BM25:
    """BM25 ranking algorithm for text search"""

    def __init__(self, k1=1.5, b=0.75):
        self.k1 = k1
        self.b = b
        self.corpus = []
        self.doc_lengths = []
        self.avgdl = 0
        self.idf = {}
        self.doc_freqs = defaultdict(int)
        self.N = 0
        self._term_freqs = []  # precomputed per-doc term frequencies

    def tokenize(self, text):
        """Keep Latin words and adjacent pairs of Chinese characters."""
        raw = str(text).lower()
        return re.findall(r"[a-z0-9]{2,}", raw) + re.findall(r"(?=([\u3400-\u9fff]{2}))", raw)

    def fit(self, documents):
        """Build BM25 index from documents"""
        self.corpus = [self.tokenize(doc) for doc in documents]
        self.N = len(self.corpus)
        if self.N == 0:
            return
        self.doc_lengths = [len(doc) for doc in self.corpus]
        self.avgdl = sum(self.doc_lengths) / self.N or 1.0

        self._term_freqs = []
        for doc in self.corpus:
            tf = defaultdict(int)
            for word in doc:
                tf[word] += 1
            self._term_freqs.append(tf)
            for word in tf:
                self.doc_freqs[word] += 1

        for word, freq in self.doc_freqs.items():
            self.idf[word] = log((self.N - freq + 0.5) / (freq + 0.5) + 1)

    def score(self, query):
        """Score all documents against query"""
        query_tokens = self.tokenize(query)
        scores = []

        for idx in range(self.N):
            score = 0
            doc_len = self.doc_lengths[idx]
            term_freqs = self._term_freqs[idx]

            for token in query_tokens:
                if token in self.idf:
                    tf = term_freqs.get(token, 0)
                    idf = self.idf[token]
                    numerator = tf * (self.k1 + 1)
                    denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / self.avgdl)
                    score += idf * numerator / denominator

            scores.append((idx, score))

        return sorted(scores, key=lambda x: x[1], reverse=True)

    def vocabulary(self):
        """All indexed terms, for suggestion/typo-recovery purposes."""
        return list(self.idf.keys())
