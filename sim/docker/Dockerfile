# AFLA simulation image: Ubuntu 24.04 + Gazebo Harmonic (no ROS needed).
#
# Contains everything needed to:
#   * run the Gazebo world (server headless via EGL, or with GUI over X11)
#   * build the native MCU simulator (same firmware core as the UNO Q sketch)
#   * run the Linux-side AFLA app (Python + OpenCV) and its tests
#
# BASE_IMAGE can be any Ubuntu 24.04 (noble) image. If it already contains
# every package below, nothing is downloaded at all (useful on slow links):
#   docker build --build-arg BASE_IMAGE=px4io/px4-sitl-gazebo:latest-amd64 ...
ARG BASE_IMAGE=ubuntu:24.04
FROM ${BASE_IMAGE}
USER root

ARG DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG PACKAGES="gz-harmonic libgz-transport13-dev libgz-msgs10-dev \
    python3-gz-transport13 python3-gz-msgs10 \
    build-essential cmake \
    python3 python3-numpy python3-opencv python3-pytest python3-yaml \
    procps"

RUN if dpkg -s ${PACKAGES} >/dev/null 2>&1; then \
      echo "all packages already present in base image"; \
    else \
      apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gnupg lsb-release \
      && if [ ! -f /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg ]; then \
           curl -fsSL https://packages.osrfoundation.org/gazebo.gpg \
             -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
           && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
             > /etc/apt/sources.list.d/gazebo-stable.list; \
         fi \
      && apt-get update && apt-get install -y --no-install-recommends ${PACKAGES} \
      && rm -rf /var/lib/apt/lists/*; \
    fi

ENV AFLA_ROOT=/afla \
    GZ_SIM_RESOURCE_PATH=/afla/sim/worlds \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    QT_X11_NO_MITSHM=1

WORKDIR /afla
ENTRYPOINT ["/bin/bash", "-c"]
CMD ["bash"]
