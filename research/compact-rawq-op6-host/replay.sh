#!/bin/bash
# Run in a fresh copy of this directory with input/ populated as specified.
set -eu
test "$(uname -m)" = x86_64
python3 -B prepare.py

(
    cd tf
    make -j5 -k -f tensorflow/lite/tools/make/Makefile lib \
        EXTRA_CFLAGS='-O0 -fno-fast-math -ffp-contract=off' \
        EXTRA_CXXFLAGS='-include cstdint -include limits -include cstring -include string -include algorithm -DTF_LITE_DISABLE_X86_NEON'
) > build.log 2>&1

d=tf/tensorflow/lite/tools/make/downloads
lib=tf/tensorflow/lite/tools/make/gen/linux_x86_64/lib/libtensorflow-lite.a
common=(-fno-fast-math -ffp-contract=off -DNDEBUG -DTF_LITE_DISABLE_X86_NEON
        -DGEMMLOWP_ALLOW_SLOW_SCALAR_FALLBACK -include cstdint -include limits
        -include cstring -include string -include algorithm)

# The old util.cpp forces _XOPEN_SOURCE=600 even with glibc headers at 700.
# Link it with the same ClassicLocale selection as the FlatBuffers callers.
g++ -O0 -std=c++11 "${common[@]}" -DTFLITE_WITHOUT_XNNPACK \
    -I tf -I "$d/flatbuffers/include" -I "$d/absl" -I "$d/gemmlowp" \
    -I "$d/ruy" -I "$d/eigen" -I "$d/farmhash/src" \
    -DFLATBUFFERS_LOCALE_INDEPENDENT=1 capture.cc "$d/flatbuffers/src/util.cpp" \
    "$lib" -o capture -lz -ldl -lm -pthread

mkdir out
./capture data out
sha256sum -c outputs.sha256
for profile in tf historic; do
    if test "$profile" = tf; then inc="$d/gemmlowp"; else inc=historic; fi
    g++ -O2 -std=c++20 "${common[@]}" -fsanitize=undefined \
        -fno-sanitize-recover=undefined -I "$inc" -I tf -I "$d/flatbuffers/include" \
        signed.cpp tf/tensorflow/lite/kernels/internal/quantization_util.cc \
        -o "signed-$profile"
    "./signed-$profile" > "$profile.txt"
    cmp expected.txt "$profile.txt"
done
cat tf.txt
echo "Both gemmlowp revisions agree with the expected arithmetic checks."
