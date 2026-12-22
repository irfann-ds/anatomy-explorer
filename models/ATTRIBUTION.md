# Anatomy model attribution

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution-Share Alike 2.1 Japan.

- Original dataset: [BodyParts3D](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html), release 3.0 (20110915), polygon reduction 95%.
- Copy used: binary STL conversions of that release in [Kevin-Mattheus-Moerman/BodyParts3D](https://github.com/Kevin-Mattheus-Moerman/BodyParts3D) at commit `f0eeb6e` (`assets/BodyParts3D_data/stl/`), which distributes the data under CC BY-SA 2.1 Japan.
- Retrieved: 2026-10-16. Every input file is pinned by SHA-256 in [manifest.json](manifest.json) and `scripts/model-inputs.json`.
- Model/data license: [CC BY-SA 2.1 Japan](https://creativecommons.org/licenses/by-sa/2.1/jp/deed.en). `skeleton.glb` is an adaptation and is shared under the same license.
- Original work: Mitsuhashi et al., “BodyParts3D: 3D structure database for anatomical concepts”, Nucleic Acids Research 37 (2009), D782–D785. [DOI](https://doi.org/10.1093/nar/gkn613).

Changes by OrganUI: selected 242 bone, cartilage and disc meshes, welded duplicate STL vertices, simplified each mesh with meshoptimizer (2.1 million to about 277,000 triangles), recentered and uniformly scaled coordinates, changed axes from Z-up to Y-up, recomputed smooth normals, assigned illustrative colors, and converted STL to GLB. No sculpting or invented anatomy.

The MIT license for original application code does not relicense this model or its derived screenshots. Preserve this attribution, the license link and the modification notice when redistributing the model or images of it. DBCLS does not endorse this demonstration. The source can contain missing or incorrect anatomical representations.

## Organs (`organs.glb`)

`organs.glb` is a separate adaptation of the same BodyParts3D 3.0 STL copy at the same commit, also shared under CC BY-SA 2.1 Japan. Changes: selected organ meshes, joined a few multi-part structures (such as the superior temporal gyri), welded and simplified the meshes with fast-simplification, applied the same centering, scale and axes as `skeleton.glb`, and assigned illustrative colors. It was built with `tools/build_organs.py`, not by OrganUI.

## Muscles (`muscles.glb`)

BodyParts3D, © The Database Center for Life Science licensed under [CC Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

`muscles.glb` is adapted from the [official archive](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html), release 3.0 (20110915), polygon reduction 99%, retrieved 2026-12-22. Changes: selected muscle meshes, joined separately modelled heads and parts into whole muscles, simplified them with fast-simplification, applied the same centering, scale and axes as `skeleton.glb`, and assigned illustrative colors. It was built with `tools/build_muscles.py`.

## Vessels and nerves (`vessels.glb`, `nerves.glb`)

BodyParts3D, © The Database Center for Life Science licensed under [CC Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

Adapted from the [official archive](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html), retrieved 2026-12-22, polygon reduction 99%. The aorta, venae cavae, pulmonary vessels and vessels of the heart are from release 3.0, in their original positions. All other vessels and the nerves are from release 4.0, whose body has different proportions, and were **moved to fit** the release 3.0 body: parts found in both releases were aligned, and that movement was interpolated to the vessels. Typical error measured on held-out parts was about 0.5 mm in the head, 2 mm in the arms, 3 mm in the legs and 4 mm in the trunk, with larger errors in places. Other changes: joined branches into named vessels, simplified the meshes, and assigned illustrative colors. Built with `tools/build_vessels.py`.

## Compression

All five model files were afterwards compressed with `tools/pack.py`, and `skeleton.glb` was renamed to `bones.glb`: coordinates rounded to about 0.03 mm, stored normals and materials removed (the viewer recreates them), and buffers compressed with meshoptimizer. No triangles were removed at this step.

## Descriptions

The texts in `content.json` were written for this site, mainly from OpenStax *Anatomy and Physiology 2e* ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), free at [openstax.org](https://openstax.org/details/books/anatomy-and-physiology-2e)), StatPearls and US National Institutes of Health pages. No anatomy expert has reviewed them yet. Sources are listed with each part on the site.
