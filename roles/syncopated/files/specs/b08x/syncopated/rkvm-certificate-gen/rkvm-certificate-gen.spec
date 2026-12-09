Name:           rkvm-certificate-gen
Version:        0.7.1
Release:        1%{?dist}
Summary:        TLS certificate generator for rkvm

License:        MIT
URL:            https://github.com/htrefil/rkvm
# upstream tags carry no leading v
Source0:        %{url}/archive/refs/tags/%{version}.tar.gz
Source1:        vendor.tar.zst

BuildRequires:  cargo-rpm-macros
# rust linking needs a C compiler; gcc is not in mock's minimal buildroot
BuildRequires:  gcc

# Bin-only crate: do not install sources into the cargo registry
%global cargo_install_lib false

# debugsource copies vendor/*.rs; brp-mangle-shebangs reads Rust inner
# attributes as broken shebangs
%global debug_package %{nil}

# aws-lc-sys is in the vendor tree via the workspace lockfile; it rejects
# RPM's -O2 (docs/packaging/rust.md)
%global build_cflags %(echo "%{build_cflags}" | sed 's/ *-O2//g')

%description
rkvm shares keyboard and mouse across multiple Linux machines over the
network. The server is the machine controlling the keyboard and mouse and
relays input events to the connected clients. This package provides
rkvm-certificate-gen, which generates the self-signed TLS certificate and
key pair an rkvm server presents to clients.

%prep
%autosetup -n rkvm-%{version} -p1 -a 1
%cargo_prep -v vendor-deps
cat vendor-deps/git-sources.conf >> .cargo/config.toml

%build
# %%cargo_build cannot select a workspace member; -p builds
# rkvm-certificate-gen only
%{__cargo} build %{?_smp_mflags} -Z avoid-dev-deps --profile rpm -p %{name}

%install
install -Dm755 target/release/%{name} %{buildroot}%{_bindir}/%{name}

%check
%{buildroot}%{_bindir}/%{name} --help

%files
%license LICENSE
%doc README.md
%{_bindir}/%{name}

%changelog
* Mon Dec 07 2026 Robert Pannick <rwpannick@gmail.com> - 0.7.1-1
- Initial package
