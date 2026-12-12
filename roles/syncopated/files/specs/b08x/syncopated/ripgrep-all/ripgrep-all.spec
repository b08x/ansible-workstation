Name:           ripgrep-all
Version:        0.10.10
Release:        1%{?dist}
Summary:        Search tool like ripgrep, but also for PDFs, E-Books, Office documents, and archives

# SPDX license expression per Cargo.toml license field and LICENSE.md
License:        AGPL-3.0-or-later
URL:            https://github.com/phiresky/ripgrep-all
Source0:        https://github.com/phiresky/ripgrep-all/archive/refs/tags/v%{version}.tar.gz

BuildRequires:  cargo-rpm-macros
BuildRequires:  cargo
BuildRequires:  rust

# Bin-only crate (binary "rga"): do not install sources into the cargo registry
%global cargo_install_lib false

# rga shells out to external helpers for some formats; keep them as soft
# dependencies per Fedora practice (Recommends, not hard Requires).
Recommends:     poppler-utils%{?_isa}
Recommends:     unzip%{?_isa}

%description
rga ("ripgrep-all") is a wrapper around ripgrep that lets you search not only
plain text files but also PDFs, E-Books, Office documents, zip, tar.gz, and
other archive formats. It delegates to external tools (e.g. pdftotext, unzip)
for the non-text formats, so those are recommended but not required.

%prep
%autosetup -n %{name}-%{version} -p1
# Workspace vendor-blob policy: no vendor tarball is committed under
# files/specs/. Vendor the crate closure at prep time from the unpacked
# Source0 only (the Rust analogue of `go mod vendor` in dive.spec), then let
# %cargo_prep wire up .cargo/config.toml for the offline mock build.
cargo vendor --versioned-dirs vendor
%cargo_prep -v vendor

%build
%cargo_build

%check
# Pure-Rust crate; the upstream test suite runs fine inside a mock chroot.
%cargo_test

%install
%cargo_install

%files
%license LICENSE.md
%doc README.md
# Cargo.toml [[bin]] name is "rga", not the package name
%{_bindir}/rga

%changelog
* Sat Dec 12 2026 Robert Pannick <rwpannick@gmail.com> - 0.10.10-1
- Initial package
