"""
kalman.py : filtre de Kalman 2D pour estimer la position du robot.

Principe (plan.md, section 6.4)
-------------------------------
Le filtre maintient, pour chaque essai :
  * x_hat : la position estimée (2,)
  * P     : la matrice de covariance de l'erreur d'estimation (2, 2).
            sqrt(valeur propre max de P) = "incertitude" en mètres (1 sigma).

À chaque pas de temps (PRÉDICTION, on intègre la commande connue) :
        x_hat <- x_hat + u·dt             (u = vitesse commandée)
        P     <- P + Q                     (Q = bruit de processus, robot.py)
   => l'incertitude GRANDIT tant qu'on ne mesure rien.

À chaque mesure z (MISE À JOUR, toutes les Ts secondes) :
        K     = P (P + R)^-1               (gain de Kalman, R = bruit capteur)
        x_hat <- x_hat + K (z - x_hat)
        P     <- (I - K) P
   => l'incertitude DIMINUE. Le gain K dose la confiance entre prédiction
      (si P petit) et mesure (si R petit).

Pourquoi Kalman ? Modèle linéaire + bruits gaussiens : c'est l'estimateur
optimal, et il fournit P, dont la règle de déclenchement B a besoin.

Implémentation : vectorisée sur N essais (x_hat : (N, 2), P : (N, 2, 2)).
Pour la vitesse, l'inverse et la valeur propre max des matrices 2x2 sont
calculées par des formules explicites plutôt qu'avec np.linalg.
"""

from __future__ import annotations

import numpy as np


# -----------------------------------------------------------------------------
# Petits outils pour des piles de matrices 2x2 symétriques
# -----------------------------------------------------------------------------
def inv2x2(M: np.ndarray) -> np.ndarray:
    """Inverse d'une pile de matrices 2x2 : M^-1 = adj(M) / det(M)."""
    a, b = M[..., 0, 0], M[..., 0, 1]
    c, d = M[..., 1, 0], M[..., 1, 1]
    det = a * d - b * c
    inv = np.empty_like(M)
    inv[..., 0, 0] = d
    inv[..., 0, 1] = -b
    inv[..., 1, 0] = -c
    inv[..., 1, 1] = a
    return inv / det[..., None, None]


def max_eigval_sym2x2(M: np.ndarray) -> np.ndarray:
    """Plus grande valeur propre d'une pile de matrices 2x2 symétriques.

    lambda_max = (a + d)/2 + sqrt(((a - d)/2)² + b²)
    """
    a, b, d = M[..., 0, 0], M[..., 0, 1], M[..., 1, 1]
    return 0.5 * (a + d) + np.sqrt((0.5 * (a - d)) ** 2 + b**2)


# -----------------------------------------------------------------------------
# Le filtre
# -----------------------------------------------------------------------------
class KalmanFilter2D:
    """Filtre de Kalman sur la position 2D, pour N essais en parallèle."""

    def __init__(self, x0_hat: np.ndarray, sigma0: float):
        """
        x0_hat : estimation initiale (N, 2) (point d'injection supposé)
        sigma0 : incertitude initiale (m), identique sur les deux axes
        """
        self.x_hat = np.array(x0_hat, dtype=float)
        n = self.x_hat.shape[0]
        self.P = np.tile(sigma0**2 * np.eye(2), (n, 1, 1))

    def predict(self, u: np.ndarray, dt: float, q_var: np.ndarray) -> None:
        """Étape de prédiction.

        u     : vitesse commandée connue du contrôleur (N, 2)
        q_var : variance du bruit de processus par axe (N,) -> Q = q_var·I
        """
        self.x_hat = self.x_hat + u * dt
        self.P = self.P.copy()
        self.P[:, 0, 0] += q_var
        self.P[:, 1, 1] += q_var

    def update(self, z: np.ndarray, R: np.ndarray) -> None:
        """Étape de mise à jour avec une mesure z (N, 2) de covariance R (2, 2)."""
        S = self.P + R                                  # covariance de l'innovation
        K = self.P @ inv2x2(S)                          # gain de Kalman (N, 2, 2)
        innovation = z - self.x_hat                     # écart mesure - prédiction
        self.x_hat = self.x_hat + np.einsum("nij,nj->ni", K, innovation)
        I = np.eye(2)
        self.P = (I - K) @ self.P
        # Re-symétrisation : évite la dérive numérique de P au fil des mises à jour.
        self.P = 0.5 * (self.P + np.transpose(self.P, (0, 2, 1)))

    def uncertainty(self) -> np.ndarray:
        """Incertitude 1 sigma (m) selon la direction la moins bien connue : sqrt(lambda_max(P))."""
        return np.sqrt(max_eigval_sym2x2(self.P))
