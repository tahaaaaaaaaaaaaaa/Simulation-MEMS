"""
simulation.py : boucle principale  MESURER -> DÉCIDER -> AGIR.

C'est le chef d'orchestre : il crée les objets (œil, robot, capteur, filtre,
contrôleur) à partir de la configuration, puis fait avancer le temps.

Déroulé d'un pas de temps dt (pour N essais Monte Carlo en parallèle)
--------------------------------------------------------------------
  1. DÉCIDER : le contrôleur calcule direction + fréquence à partir de x_hat.
  2. AGIR    : le robot bouge réellement (x_true) avec la vitesse RÉELLE
               (décrochage possible) + Brownien + bruit d'actionnement,
               puis rebondit éventuellement sur la paroi.
  3. MESURER : le filtre prédit avec la vitesse que le contrôleur CROIT avoir
               imposée ; si une mesure arrive (toutes les Ts), il se corrige.
  4. Sécurité : contacts avec la rétine hors cible, distance minimale.
  5. Déclenchement : la règle A ou B décide de libérer (sur x_hat et P).
La boucle s'arrête quand tous les essais ont libéré, ou à t_max (échec).

La phase de diffusion du médicament (drug.py) est lancée APRÈS la mission,
à partir des positions réelles de libération : `run_full`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import Config
from .controller import Controller
from .drug import DoseResult, DrugModel
from .eye import Eye
from .kalman import KalmanFilter2D, inv2x2
from .robot import Robot
from .sensor import Sensor


@dataclass
class History:
    """Trajectoires enregistrées (pour les figures et l'animation)."""

    t: np.ndarray            # (T,) instants
    x_true: np.ndarray       # (T, N, 2) positions réelles
    x_hat: np.ndarray        # (T, N, 2) positions estimées
    sigma: np.ndarray        # (T, N) incertitude 1 sigma du filtre
    t_meas: np.ndarray       # (M,) instants des mesures
    z: np.ndarray            # (M, N, 2) mesures brutes


@dataclass
class MissionResult:
    """Résultats d'une mission (N essais). Tous les tableaux ont N lignes."""

    released: np.ndarray          # libération effectuée ?
    t_release: np.ndarray         # instant de libération (nan si aucune)
    x_release_true: np.ndarray    # position réelle à la libération (N, 2)
    x_release_hat: np.ndarray     # position estimée à la libération (N, 2)
    sigma_release: np.ndarray     # incertitude du filtre à la libération
    success: np.ndarray           # libération DANS la zone cible (vérité terrain)
    dist_release: np.ndarray      # distance réelle à la cible à la libération
    wall_contacts: np.ndarray     # nb de contacts avec la rétine hors cible
    min_dist_retina: np.ndarray   # distance minimale à la rétine hors cible
    sq_err_sum: np.ndarray        # somme des erreurs² d'estimation (pour la RMSE)
    nees_sum: np.ndarray          # somme des NEES (cohérence de P, voir summary)
    n_steps: np.ndarray           # nb de pas pris en compte dans les sommes
    f_so: float                   # fréquence de décrochage du robot (Hz)
    v_max: float                  # vitesse maximale synchrone (m/s)
    history: History | None = None
    extra: dict = field(default_factory=dict)

    @property
    def rmse(self) -> np.ndarray:
        """Erreur quadratique moyenne d'estimation |x_hat - x_true| par essai (m)."""
        return np.sqrt(self.sq_err_sum / np.maximum(self.n_steps, 1))

    def summary(self) -> dict:
        """Métriques principales agrégées (plan.md, section 8)."""
        n = len(self.released)
        rel = self.released
        return {
            "n_trials": n,
            "taux_liberation": rel.mean(),
            "taux_succes": self.success.mean(),
            "temps_mission_moyen_s": np.nanmean(self.t_release) if rel.any() else np.nan,
            "distance_finale_moy_mm": np.nanmean(self.dist_release) * 1e3 if rel.any() else np.nan,
            "contacts_paroi_moy": self.wall_contacts.mean(),
            "essais_avec_contact": (self.wall_contacts > 0).mean(),
            "rmse_estimation_um": self.rmse.mean() * 1e6,
            # NEES moyen : vaut 2 (dimension de l'état) si P est cohérente avec
            # l'erreur réelle ; > 2 = filtre trop confiant, < 2 = trop prudent.
            "nees_moyen": (self.nees_sum.sum() / max(self.n_steps.sum(), 1)),
        }


# -----------------------------------------------------------------------------
def build_components(cfg: Config, rng: np.random.Generator):
    """Crée les objets du simulateur. Exposé pour les expériences et les tests."""
    robot = Robot(cfg.robot, cfg.fluid, cfg.field)
    eye = Eye(cfg.eye, robot_radius=robot.a)
    sensor = Sensor(cfg.sensor, cfg.sim.dt, rng)
    controller = Controller(cfg.controller, eye, robot)
    return eye, robot, sensor, controller


def run_mission(cfg: Config, n_trials: int = 1, rng: np.random.Generator | None = None,
                record: bool = False, oracle: bool = False) -> MissionResult:
    """Simule N missions indépendantes en parallèle (vectorisé).

    cfg      : configuration (voir config.yaml)
    n_trials : nombre d'essais Monte Carlo
    rng      : générateur aléatoire ; par défaut, graine cfg.sim.seed
    record   : enregistre les trajectoires (pour figures / animation)
    oracle   : cas IDÉAL de la phase 3 : le contrôleur voit x_true au lieu de
               x_hat (et une incertitude nulle). Sert uniquement de référence.
    """
    rng = np.random.default_rng(cfg.sim.seed) if rng is None else rng
    eye, robot, sensor, controller = build_components(cfg, rng)
    dt = cfg.sim.dt
    N = n_trials

    # --- État initial ---------------------------------------------------------
    x_true = np.tile(eye.start_point, (N, 1))
    # Le point d'injection n'est connu qu'à sigma_init près.
    x0_hat = x_true + cfg.sensor.sigma_init * rng.standard_normal((N, 2))
    kf = KalmanFilter2D(x0_hat, cfg.sensor.sigma_init)

    released = np.zeros(N, dtype=bool)
    t_release = np.full(N, np.nan)
    x_rel_true = np.full((N, 2), np.nan)
    x_rel_hat = np.full((N, 2), np.nan)
    sigma_rel = np.full(N, np.nan)
    contacts = np.zeros(N, dtype=int)
    in_contact_prev = np.zeros(N, dtype=bool)
    min_dist_retina = np.full(N, np.inf)
    sq_err_sum = np.zeros(N)
    nees_sum = np.zeros(N)
    n_steps_used = np.zeros(N, dtype=int)

    # Enregistrement (optionnel)
    rec_t, rec_xt, rec_xh, rec_sig, rec_tm, rec_z = [], [], [], [], [], []
    if record:
        rec_t.append(0.0); rec_xt.append(x_true.copy()); rec_xh.append(kf.x_hat.copy())
        rec_sig.append(kf.uncertainty())

    n_total = int(round(cfg.sim.t_max / dt))
    for k in range(n_total):
        t = (k + 1) * dt   # instant à la FIN du pas

        # 1. DÉCIDER : commande calculée sur l'estimation (ou la vérité si oracle)
        x_seen = x_true if oracle else kf.x_hat
        direction, f_cmd = controller.command(x_seen, released)
        u_model = direction * robot.predicted_speed(f_cmd)[:, None]   # ce que croit le contrôleur
        u_true = direction * robot.actual_speed(f_cmd)[:, None]       # ce qui se passe vraiment

        # 2. AGIR : mouvement réel + rebond sur la paroi
        x_true = robot.step(x_true, u_true, dt, rng)
        x_true = eye.enforce_wall(x_true)

        # 3. MESURER : prédiction du filtre, puis correction si une mesure arrive
        kf.predict(u_model, dt, robot.process_noise_var(np.linalg.norm(u_model, axis=-1), dt))
        if sensor.is_measurement_step(k):
            z = sensor.measure(x_true)
            kf.update(z, sensor.R)
            if record:
                rec_tm.append(t); rec_z.append(z.copy())

        # Statistiques d'estimation (pendant la phase active uniquement)
        active = ~released
        err = kf.x_hat - x_true
        sq_err_sum += np.where(active, np.sum(err**2, axis=-1), 0.0)
        # NEES = e^T P^-1 e (Normalized Estimation Error Squared)
        nees = np.einsum("ni,nij,nj->n", err, inv2x2(kf.P), err)
        nees_sum += np.where(active, nees, 0.0)
        n_steps_used += active

        # 4. SÉCURITÉ : on compte les ENTRÉES dans la zone interdite (événements)
        in_contact = eye.unsafe_contact(x_true)
        contacts += in_contact & ~in_contact_prev & active
        in_contact_prev = in_contact
        min_dist_retina = np.minimum(min_dist_retina,
                                     np.where(active, eye.distance_to_retina_off_target(x_true), np.inf))

        # 5. DÉCLENCHEMENT : décision sur x_hat et P (ou sur la vérité si oracle)
        if oracle:
            P_seen = np.zeros_like(kf.P)
        else:
            P_seen = kf.P
        trigger = controller.should_release(x_seen, P_seen) & ~released
        if np.any(trigger):
            released |= trigger
            t_release[trigger] = t
            x_rel_true[trigger] = x_true[trigger]
            x_rel_hat[trigger] = kf.x_hat[trigger]
            sigma_rel[trigger] = kf.uncertainty()[trigger]

        if record:
            rec_t.append(t); rec_xt.append(x_true.copy()); rec_xh.append(kf.x_hat.copy())
            rec_sig.append(kf.uncertainty())

        if released.all():
            break

    # --- Bilan ----------------------------------------------------------------
    dist_rel = np.where(released, eye.distance_to_target(np.nan_to_num(x_rel_true)), np.nan)
    success = released & (dist_rel < eye.r_target)

    history = None
    if record:
        history = History(
            t=np.array(rec_t), x_true=np.array(rec_xt), x_hat=np.array(rec_xh),
            sigma=np.array(rec_sig), t_meas=np.array(rec_tm),
            z=np.array(rec_z) if rec_z else np.zeros((0, N, 2)),
        )

    return MissionResult(
        released=released, t_release=t_release, x_release_true=x_rel_true,
        x_release_hat=x_rel_hat, sigma_release=sigma_rel, success=success,
        dist_release=dist_rel, wall_contacts=contacts, min_dist_retina=min_dist_retina,
        sq_err_sum=sq_err_sum, nees_sum=nees_sum, n_steps=n_steps_used,
        f_so=robot.f_so, v_max=robot.v_max, history=history,
    )


def run_full(cfg: Config, n_trials: int = 1, rng: np.random.Generator | None = None,
             record: bool = False, oracle: bool = False) -> tuple[MissionResult, DoseResult]:
    """Mission complète : navigation + libération + diffusion du médicament."""
    mission = run_mission(cfg, n_trials, rng=rng, record=record, oracle=oracle)
    eye = Eye(cfg.eye, robot_radius=cfg.robot.a)
    drug = DrugModel(cfg.drug, eye)
    doses = drug.simulate(np.nan_to_num(mission.x_release_true), mission.released)
    return mission, doses
