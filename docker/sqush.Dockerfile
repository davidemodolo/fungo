# Builds the patched llama.cpp from the Sqush repo and runs serve.sh --vision.
# The Sqush source arrives as the `sqush` additional build context (see Makefile target
# `sqush-src`, which copies it without models/ and tools/).
ARG CUDA_VERSION=12.9.1

FROM nvidia/cuda:${CUDA_VERSION}-devel-ubuntu24.04 AS build
ARG CUDA_ARCH=86
RUN apt-get update && apt-get install -y --no-install-recommends \
      git cmake ninja-build curl ca-certificates python3 build-essential libcurl4-openssl-dev \
    && rm -rf /var/lib/apt/lists/*
COPY --from=sqush . /opt/sqush
WORKDIR /opt/sqush
# No GPU driver exists while building: link against the CUDA driver API stub.
ENV LIBRARY_PATH=/usr/local/cuda/lib64/stubs
RUN ln -s /usr/local/cuda/lib64/stubs/libcuda.so /usr/local/cuda/lib64/stubs/libcuda.so.1
ENV LD_LIBRARY_PATH=/usr/local/cuda/lib64/stubs
RUN CUDA_ARCH=${CUDA_ARCH} JOBS=$(nproc) ./build.sh

FROM nvidia/cuda:${CUDA_VERSION}-runtime-ubuntu24.04 AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
      curl ca-certificates libcurl4 libgomp1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/sqush
COPY --from=build /opt/sqush/serve.sh /opt/sqush/serve.sh
COPY --from=build /opt/sqush/llama.cpp/build/bin /opt/sqush/llama.cpp/build/bin
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility \
    HOST=0.0.0.0 PORT=8080 MODEL_DIR=/models CACHE_RAM=8192
EXPOSE 8080
ENTRYPOINT ["/opt/sqush/serve.sh"]
CMD ["--vision"]
