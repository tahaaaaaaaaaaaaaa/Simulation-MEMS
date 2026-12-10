# Références

## Article principal

- M. Sitti et al., « Biomedical Applications of Untethered Mobile Milli/Microrobots », *Proc. IEEE*, vol. 103, no. 2, pp. 205–224, 2015. DOI : 10.1109/JPROC.2014.2385105. (PDF dans le dossier du projet.)

## Lien entre les modules et l'article

| Module | Défi de l'article | Section |
|---|---|---|
| `src/robot.py` (bas Reynolds, Brownien) | Mobilité | III-D |
| `src/field.py` (couple, décrochage) | Mobilité, actionnement magnétique | III-D |
| `src/sensor.py`, `src/kalman.py` | Localisation | III-F |
| `src/controller.py` (règles A et B) | Conception, portes logiques multi-marqueurs | III-A |
| `src/drug.py` (libération, dose) | Thérapie ciblée | II-C |
| `src/eye.py` (contacts, marge `d_safe`) | Sécurité | III-H |

## À consulter en priorité (liste de références de l'article)

- [167] E. M. Purcell, « Life at low Reynolds number », *Am. J. Phys.*, 1977.
- [33] C. Pawashe, S. Floyd, M. Sitti, modélisation d'un microrobot magnétique non attaché, *Int. J. Robot. Res.*, 2009.
- [34] L. Zhang et al., propriétés de nage des flagelles bactériens artificiels, *Nano Lett.*, 2009.
- [87] O. Ergeneman et al., capteur optique d'oxygène magnétique intraoculaire, *IEEE Sensors J.*, 2008.
- [103] F. Ullrich et al., micro-robots pour la chirurgie intraoculaire, *Invest. Ophthalmol. Vis. Sci.*, 2013.
- [145] O. Ergeneman et al., mesure d'oxygène in vitro avec des micro-robots intraoculaires, *IEEE Trans. Biomed. Eng.*, 2012.
- [198] E. Diller, M. Sitti, « Micro-scale mobile robotics », *Foundations and Trends in Robotics*, 2013.

## À chercher hors de l'article

- Propriétés physiques du vitré (viscosité, viscoélasticité).
- Techniques d'imagerie et de localisation pour l'œil.
- Cinétique de libération et diffusion d'un médicament intravitréen (anti-VEGF).
- Dimensions de la macula et de la fovéa.
