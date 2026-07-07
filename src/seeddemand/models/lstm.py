from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from torch import nn

from seeddemand.models.base import future_index


def _month_encoding(index: pd.DatetimeIndex) -> np.ndarray:
    month = index.month.to_numpy()
    return np.column_stack([np.sin(2 * np.pi * month / 12), np.cos(2 * np.pi * month / 12)]).astype(
        np.float32
    )


class _Net(nn.Module):
    def __init__(self, n_features: int, hidden: int) -> None:
        super().__init__()
        self.lstm = nn.LSTM(n_features, hidden, batch_first=True)
        self.head = nn.Linear(hidden, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        output, _ = self.lstm(x)
        return self.head(output[:, -1, :]).squeeze(-1)


class LSTMForecaster:
    def __init__(
        self,
        window: int = 24,
        hidden: int = 16,
        epochs: int = 250,
        lr: float = 0.01,
        seed: int = 42,
        name: str = "LSTM",
    ) -> None:
        self.window = window
        self.hidden = hidden
        self.epochs = epochs
        self.lr = lr
        self.seed = seed
        self.name = name
        self._net: _Net | None = None
        self._y: pd.Series | None = None
        self._mean = 0.0
        self._std = 1.0

    def fit(self, y: pd.Series, X: pd.DataFrame | None = None) -> LSTMForecaster:
        if len(y) <= self.window + 1:
            raise ValueError(f"histórico ({len(y)}) insuficiente para janela {self.window}")
        torch.manual_seed(self.seed)
        np.random.seed(self.seed)

        self._y = y.copy()
        values = y.to_numpy(dtype=np.float32)
        self._mean = float(values.mean())
        self._std = float(values.std()) or 1.0
        scaled = (values - self._mean) / self._std
        months = _month_encoding(y.index)
        signal = np.column_stack([scaled, months])

        sequences, targets = [], []
        for end in range(self.window, len(scaled)):
            sequences.append(signal[end - self.window : end])
            targets.append(scaled[end])
        inputs = torch.tensor(np.stack(sequences))
        labels = torch.tensor(np.array(targets))

        self._net = _Net(n_features=signal.shape[1], hidden=self.hidden)
        optimiser = torch.optim.Adam(self._net.parameters(), lr=self.lr)
        loss_fn = nn.MSELoss()
        self._net.train()
        for _ in range(self.epochs):
            optimiser.zero_grad()
            loss = loss_fn(self._net(inputs), labels)
            loss.backward()
            optimiser.step()
        return self

    def predict(self, horizon: int, X_future: pd.DataFrame | None = None) -> pd.Series:
        if self._net is None or self._y is None:
            raise RuntimeError("chame fit() antes de predict()")
        self._net.eval()

        history = ((self._y.to_numpy(dtype=np.float32) - self._mean) / self._std).tolist()
        idx = future_index(self._y, horizon)
        all_months = _month_encoding(self._y.index.append(idx))

        predictions: list[float] = []
        with torch.no_grad():
            for step in range(horizon):
                end = len(self._y) + step
                window_vals = np.array(history[end - self.window : end], dtype=np.float32)
                window_months = all_months[end - self.window : end]
                x = torch.tensor(np.column_stack([window_vals, window_months])[None, :, :])
                yhat_scaled = float(self._net(x).item())
                history.append(yhat_scaled)
                predictions.append(yhat_scaled * self._std + self._mean)

        return pd.Series(np.array(predictions).clip(min=0.0), index=idx, name=self.name)
