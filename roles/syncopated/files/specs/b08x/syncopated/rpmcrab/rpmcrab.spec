Name:           rpmcrab
Version:        0.4.5
Release:        1%{?dist}
Summary:        A drop-in replacement rewrite of rpmlint in Rust. Byte-identical output contract, diverging findings.

License:        GPL-2.0-or-later
URL:            https://github.com/geckonia/rpmcrab
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz

BuildRequires:  cargo-rpm-macros
# librpmbuild-sys runs bindgen at build time; bindgen needs libclang.so,
# provided by clang-devel on both fedora-44 and epel-10.
BuildRequires:  clang-devel
# librpm-sys/librpmbuild-sys bindgen against rpm/rpmlib.h and rpm/rpmbuild.h;
# rpm-devel ships those headers and the librpm*/librpmbuild link libs.
# (rpm-devel hard-requires popt-devel, so popt.h comes along transitively —
# only rpm/rpmcli.h includes it and neither bindgen target pulls rpmcli.h.)
BuildRequires:  rpm-devel
BuildRequires:  libzstd-devel

# Bin-only crate: do not install sources into the cargo registry
%global cargo_install_lib false
# debugsource trips brp-mangle-shebangs on vendored crate inner attrs (xh, atac)
%global debug_package %{nil}

%description
A drop-in replacement rewrite of rpmlint in Rust. Byte-identical output contract, diverging findings.

%prep
%autosetup -n %{name}-%{version} -p1
# No vendor blob is shipped: vendor the crate closure from the upstream
# Cargo.lock at prep time so the build is self-sufficient from Source0 only.
cargo vendor --versioned-dirs vendor-deps
%cargo_prep -v vendor-deps
if [ -s vendor-deps/git-sources.conf ]; then
    cat vendor-deps/git-sources.conf >> .cargo/config.toml
fi

%build
# Exporting ZSTD_SYS_USE_PKG_CONFIG=1 in both phases ensures zstd-sys links 
# cleanly against system libzstd instead of recompiling its vendored C code or 
# triggering a rebuild in %%install
export ZSTD_SYS_USE_PKG_CONFIG=1
%cargo_build

%install
export ZSTD_SYS_USE_PKG_CONFIG=1
# According to the Fedora Rust Packaging Guidelines, 
# %%cargo_install should not be used for standalone application 
# packages (especially when using offline vendored dependencies via vendor-deps/), 
# as it relies on crate-registry metadata and 
# cargo install behavior that often conflicts with custom build setups
install -Dpm 0755 target/rpm/%{name} %{buildroot}%{_bindir}/%{name}

%files
%license LICENSE
%{_bindir}/rpmcrab

%changelog
* Fri Dec 11 2026 Robert Pannick <rwpannick@gmail.com> - 0.4.5-1
- Update to 0.4.5
* Thu Dec 03 2026 Robert Pannick <rwpannick@gmail.com> - 0.4.4-1
- Initial package
