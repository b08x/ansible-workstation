Name:           eww
Version:        0.6.0
Release:        16%{?dist}
Summary:        ElKowars wacky widgets

License:        MIT
URL:            https://github.com/elkowar/eww
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz
Source1:        vendor.tar.zst
Patch0:         0001-update-time-crate.patch

BuildRequires:  atk-devel
BuildRequires:  cairo-devel
BuildRequires:  cargo
BuildRequires:  dbus-devel
BuildRequires:  gdk-pixbuf2-devel
BuildRequires:  glib2-devel
BuildRequires:  gtk-layer-shell-devel
BuildRequires:  gtk3-devel
BuildRequires:  libdbusmenu-gtk3-devel
BuildRequires:  pango-devel
BuildRequires:  rustc

BuildRequires:  cargo-rpm-macros

# Bin-only crate: do not install sources into the cargo registry
%global cargo_install_lib false
# debugsource trips brp-mangle-shebangs on vendored crate inner attrs (xh, atac)
%global debug_package %{nil}

%description
Elkowars Wacky Widgets is a standalone widget system made in Rust that allows you to implement your own, custom widgets in any window manager

%prep
%autosetup -p1 -a1
%cargo_prep -v vendor-deps
if [ -s vendor-deps/git-sources.conf ]; then
    cat vendor-deps/git-sources.conf >> .cargo/config.toml
fi

%build
%cargo_build

%install
install -Dm755 target/rpm/%{name} %{buildroot}%{_bindir}/%{name}

%files
%license LICENSE
%{_bindir}/eww

%package devel
Summary:        Development files for Elkowars Wacky Widgets is a standalone widget system made in Rust that allows you to implement your own, custom widgets in any window manager
Requires:       %{name} = %{version}-%{release}

%description devel
Development files for eww.

%files devel

%changelog
* Wed Dec 02 2026 Robert Pannick <rwpannick@gmail.com> - 0.6.0-16
- Initial package
