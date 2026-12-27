# Ion-wind flow study

Regenerates `quav/data/ion_wind_runs.json`, the flow-simulation results that
`quav/ion_wind.py` and `build.py` read. Nothing else in the repository needs
this folder, OpenFOAM or gmsh.

## What it does

For each electrode layout and voltage it takes the ion force field from the 2D
field solver, adds it as a volume force to a steady 2D flow simulation of the
wing section, and records the force on the wing, and the pressure and ion force
along its skin, with the discharge on and off.

- Solver: OpenFOAM v1912 `simpleFoam`, k-omega SST, second-order upwind.
- Mesh: gmsh, about 46,000 cells, quad boundary layer with a 25 micrometre
  first cell (y+ below 1), far field 20 chords away.
- `ionForceSource.C` is a small OpenFOAM option that adds the force field and
  logs the wing force. It logs the force itself because the function objects
  in Ubuntu's OpenFOAM 1912 package fail at start-up.

## Running it (Ubuntu 24.04)

    sudo apt-get install openfoam g++ libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1
    pip install gmsh
    apt-get source --download-only openfoam        # headers are not packaged
    mkdir of && tar xf openfoam_1912*.orig.tar.bz2 -C of --strip-components=1
    sh tools/ion_wind_cfd/build.sh of
    python tools/ion_wind_cfd/study.py

About 60 runs of two to four minutes each, four at a time. `study.py` lists
the cases; finished runs are cached under `out/ion_wind_cfd`.
