# Syncopated COPR tooling container.
# Build: podman build -f Containerfile -t syncopated/tooling:dev .
# Source image for the ephemeral syncopated-tooling / syncopated-mock
# distroboxes (the retired compose stack is no longer driven).
# Replaces the rpmbuilder execution environment (EE); the ansible-builder
# wiring is not migrated.
FROM registry.fedoraproject.org/fedora:44
ENV HOME=/tmp
# mock pulls mock-core-configs which ships all four target chroot cfgs
# (verified: rpm -qf mock-core-configs-45.2-1.fc44); dnf ansible-core over
# pip = one package manager, distro-pinned.
RUN dnf5 install -y ansible-core ansible-runner ansible-lint rpm-build rpmdevtools rpmlint mock copr-cli python3-copr rpkg python3-specfile golang cargo rust-packaging go-vendor-tools pyproject-rpm-macros cargo-rpm-macros git make curl python3 python3-pip && dnf5 clean all && rm -rf /var/cache /var/log/dnf*
# EE parity.
RUN ansible-galaxy collection install containers.podman ansible.posix -p /usr/share/ansible/collections
# mock group membership enables unprivileged runs; the privileged compose
# service runs 0:0 per the rpmbuilder model.
RUN useradd --system --gid mock --home-dir /tmp --shell /usr/sbin/nologin mock-builder
