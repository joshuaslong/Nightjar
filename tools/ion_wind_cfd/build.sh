#!/bin/sh
# Build libionForce.so against the system OpenFOAM v1912 (Ubuntu 24.04 package).
# usage: build.sh <unpacked OpenFOAM v1912 source tree>   (see README.md)
set -e
S=$1/src; D=$(dirname "$0"); I=""
for d in OpenFOAM finiteVolume meshTools fvOptions OSspecific/POSIX; do
    [ -d "$S/$d/lnInclude" ] || WM_PROJECT_DIR=$1 "$1/wmake/wmakeLnInclude" "$S/$d" >/dev/null
    I="$I -I$S/$d/lnInclude"
done
g++ -std=c++11 -O2 -DOPENFOAM=1912 -DWM_DP -DWM_LABEL_SIZE=32 -DNoRepository -fPIC -shared -w \
    $I "$D/ionForceSource.C" -o "$D/libionForce.so" -L/usr/lib -lfiniteVolume -lfvOptions -lmeshTools
