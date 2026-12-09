Name:           rpmcrab
Version:        0.4.4
Release:        1%{?dist}
Summary:        A drop-in replacement rewrite of rpmlint in Rust. Byte-identical output contract, diverging findings.

License:        MIT
URL:            https://github.com/geckonia/rpmcrab
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz
Source1:        vendor.tar.zst

BuildRequires:  cargo-rpm-macros

# Bin-only crate: do not install sources into the cargo registry
%global cargo_install_lib false
# debugsource trips brp-mangle-shebangs on vendored crate inner attrs (xh, atac)
%global debug_package %{nil}

%description
A drop-in replacement rewrite of rpmlint in Rust. Byte-identical output contract, diverging findings.

%prep
%autosetup -n %{name}-%{version} -p1 -a 1
%cargo_prep -v vendor-deps
cat vendor-deps/git-sources.conf >> .cargo/config.toml

%build
%cargo_build

%install
%cargo_install

%files
%license LICENSE
%{_bindir}/rpmcrab

%changelog
* Thu Dec 03 2026 Robert Pannick <rwpannick@gmail.com> - 0.4.4-1
- Initial package
