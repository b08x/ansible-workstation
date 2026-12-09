Name:           rkvm-client
Version:        0.7.1
Release:        1%{?dist}
Summary:        Keyboard and mouse sharing across Linux machines (client)

License:        MIT
URL:            https://github.com/htrefil/rkvm
# upstream tags carry no leading v
Source0:        %{url}/archive/refs/tags/%{version}.tar.gz
Source1:        vendor.tar.zst

BuildRequires:  cargo-rpm-macros
# aws-lc-sys (via rustls) compiles C; gcc is not in mock's minimal buildroot
BuildRequires:  gcc
# aws-lc-sys (via rustls) builds C with cmake
BuildRequires:  cmake
# rkvm-input generates bindings against system libevdev at build time
BuildRequires:  pkgconfig(libevdev) >= 1.9.0
BuildRequires:  clang-devel
BuildRequires:  systemd-rpm-macros

# Bin-only crate: do not install sources into the cargo registry
%global cargo_install_lib false

# debugsource copies vendor/*.rs; brp-mangle-shebangs reads Rust inner
# attributes as broken shebangs
%global debug_package %{nil}

# aws-lc-sys (via rustls) rejects RPM's -O2 (docs/packaging/rust.md)
%global build_cflags %(echo "%{build_cflags}" | sed 's/ *-O2//g')

%description
rkvm shares keyboard and mouse across multiple Linux machines over the
network. The server is the machine controlling the keyboard and mouse and
relays input events to the connected clients. This package provides the
client, which connects to an rkvm server and feeds the received input
events to local virtual input devices via uinput.

%prep
%autosetup -n rkvm-%{version} -p1 -a 1
%cargo_prep -v vendor-deps
cat vendor-deps/git-sources.conf >> .cargo/config.toml

%build
# %%cargo_build cannot select a workspace member; -p builds rkvm-client only
%{__cargo} build %{?_smp_mflags} -Z avoid-dev-deps --profile rpm -p %{name}

%install
install -Dm755 target/release/%{name} %{buildroot}%{_bindir}/%{name}
install -Dm644 systemd/%{name}.service %{buildroot}%{_unitdir}/%{name}.service
# example config carries the auth password: root-only
install -Dm600 example/client.toml %{buildroot}%{_sysconfdir}/rkvm/client.toml

%check
%{buildroot}%{_bindir}/%{name} --help

%post
%systemd_post %{name}.service

%preun
%systemd_preun %{name}.service

%postun
%systemd_postun %{name}.service

%files
%license LICENSE
%doc README.md
%{_bindir}/%{name}
%{_unitdir}/%{name}.service
%config(noreplace) %{_sysconfdir}/rkvm/client.toml

%changelog
* Sun Dec 06 2026 Robert Pannick <rwpannick@gmail.com> - 0.7.1-1
- Initial package
