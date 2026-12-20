#!/usr/bin/env bash
# Run the pinned upstream bootstrap schedule in two hosted jobs. Only the
# first compiler and completed stage0 evaluation files cross the job boundary.
set -euo pipefail
cd "$(dirname "$0")/../rattle-src/rattle"
[[ $(uname -sm) == 'Linux x86_64' ]]
grep -qw avx2 /proc/cpuinfo
free -h
df -h .
(cd ../antt && rustup target add x86_64-unknown-linux-musl)
source bootstrap/steps.sh
export ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache
mkdir -p build/stage{1..5}
build_antt
generate_sources
bootstrap/mounts/generate.sh

if [[ $1 == first ]]; then
  compile_with_antt build/stage1/bootstrap
  exit 0
fi

[[ $1 == finish && -x build/stage1/bootstrap ]]
compile_with_prover build/stage1/bootstrap build/stage2
build_image
link build/stage1/bootstrap build/stage2 rattle --image "$image"
optimize build/stage2/rattle build/stage3
link build/stage2/rattle build/stage3 rattle --image "$image"
for stage in 4 5; do
  previous=build/stage$((stage-1))/rattle
  optimize "$previous" "build/stage$stage" -O3 --profile compiler/cli/rattle/profile.txt
  link "$previous" "build/stage$stage" rattle --image "$image"
done
diff --recursive --brief build/stage4 build/stage5
install build/stage5/rattle build/rattle
sha256sum build/rattle
