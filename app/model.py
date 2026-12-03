import numpy as np


class IALSModel:
    """Модель iALS для обучения на CPU."""

    def __init__(self, dim=32, alpha=40.0, regularization=0.1, seed=42):
        self.dim = dim
        self.alpha = alpha
        self.regularization = regularization
        self.seed = seed

    def _update(self, interactions, factors):
        counts = np.diff(interactions.indptr)
        gram = factors.T @ factors
        identity = np.eye(self.dim)
        updated = np.zeros((interactions.shape[0], self.dim))
        for count in np.unique(counts[counts > 0]):
            rows = np.flatnonzero(counts == count)
            for batch in np.array_split(rows, (len(rows) + 255) // 256):
                offsets = interactions.indptr[batch, None] + np.arange(count)
                seen = factors[interactions.indices[offsets]]
                system = gram + self.alpha * (seen.transpose(0, 2, 1) @ seen)
                system += self.regularization * count * identity
                target = (1 + self.alpha) * seen.sum(axis=1)
                updated[batch] = np.linalg.solve(system, target[..., None])[..., 0]
        return updated

    def fit(self, interactions, iterations):
        rng = np.random.default_rng(self.seed)
        self.items = rng.normal(scale=1 / np.sqrt(self.dim), size=(interactions.shape[1], self.dim))
        transpose = interactions.T.tocsr()
        for _ in range(iterations):
            self.users = self._update(interactions, self.items)
            self.items = self._update(transpose, self.users)
        return self


class TrackRecommender:
    def __init__(self, artifact):
        with np.load(artifact, allow_pickle=False) as data:
            self.users = data["users"]
            self.items = data["items"]
            self.track_ids = data["track_ids"]
            self.user_index = {int(uid): row for row, uid in enumerate(data["user_ids"])}
            self.history = data["history"]
            self.indptr = data["indptr"]

    def recommend(self, user_id):
        row = self.user_index[user_id]
        seen = self.history[self.indptr[row]:self.indptr[row + 1]]
        scores = self.items @ self.users[row]
        scores[seen] = -np.inf
        ranked = np.argsort(-scores, kind="stable")[:10]
        return [(int(self.track_ids[i]), float(scores[i])) for i in ranked if np.isfinite(scores[i])]
