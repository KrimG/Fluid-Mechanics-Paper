"""Seeded additive white Gaussian noise (independent stream per sensor)."""
import numpy as np


def gaussian_noise(n, std_Pa, seed):
    if std_Pa < 0:
        raise ValueError("noise std must be >= 0")
    return np.random.default_rng(seed).normal(0.0, 1.0, n) * std_Pa
