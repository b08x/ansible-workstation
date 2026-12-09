%global commit dbb8b721fe43d2feca8a22cfac9a387a6c38a180
%global shortcommit %(c=%{commit}; echo ${c:0:7})
%global git_rel .git%{shortcommit}
%global source_name SwayOSD
%global alt_pkg_name swayosd

Name:           swayosd
Version:		0.3.2
Release:		1%{?dist}
Summary:		A GTK based on screen display for keyboard shortcuts like caps-lock and volume.
License:		GPL-3.0
Group:          Productivity

Url:			https://github.com/ErikReider/swayosd
Source:         %{url}/archive/refs/tags/v%{version}.tar.gz
Source1:		vendor.tar.zst


BuildRequires:	rust
BuildRequires:	cargo
BuildRequires:	cargo-rpm-macros >= 25
BuildRequires:	meson
BuildRequires:	gtk3-devel
BuildRequires:  gtk4-devel
BuildRequires:	glib2-devel
BuildRequires:	sassc
BuildRequires:	libudev-devel
BuildRequires:	libevdev-devel
BuildRequires:	atk-devel
BuildRequires:	cairo-gobject-devel
BuildRequires:	gtk-layer-shell-devel
BuildRequires:	libinput-devel
BuildRequires:	pulseaudio-libs
BuildRequires:	systemd-rpm-macros
BuildRequires:	systemd

# Bin-only crate: do not install sources into the cargo registry
%global cargo_install_lib false
# debugsource trips brp-mangle-shebangs on vendored crate inner attrs (xh, atac)
%global debug_package %{nil}

%description
An OSD window for common actions like volume and capslock.

%prep
%autosetup -n %{source_name}-%{version} -p1 -a1
%cargo_prep -v vendor-deps
if [ -s vendor-deps/git-sources.conf ]; then
    cat vendor-deps/git-sources.conf >> .cargo/config.toml
fi

%build
%meson
%meson_build
%{cargo_license_summary}
%{cargo_license} > LICENSE.dependencies
%{cargo_vendor_manifest}

%install
%meson_install
rm %{buildroot}/usr/share/licenses/swayosd/LICENSE
#mkdir -p %{buildroot}%{_unitdir}
#mv %{buildroot}%{_libdir}/systemd/system/swayosd-libinput-backend.service %{buildroot}%{_unitdir}/swayosd-libinput-backend.service

%files
%doc LICENSE LICENSE.dependencies
%{_bindir}/swayosd-client
%{_bindir}/swayosd-libinput-backend
%{_bindir}/swayosd-server
%{_sysconfdir}/xdg/swayosd/style.css
%{_unitdir}/swayosd-libinput-backend.service
%{_libdir}/udev/rules.d/99-swayosd.rules
%{_datadir}/dbus-1/system-services/org.erikreider.swayosd.service
%{_datadir}/dbus-1/system.d/org.erikreider.swayosd.conf
%{_datadir}/polkit-1/actions/org.erikreider.swayosd.policy
%{_datadir}/polkit-1/rules.d/org.erikreider.swayosd.rules

%changelog
* Mon Dec 07 2026 Robert Pannick <rwpannick@gmail.com> - 0.3.2-1
- Update to 0.3.2 with vendored Rust dependencies
* Sun Jan 05 2025 Maximizer  <maximizerr@ik.me> - 0.1.0-1.gitdbb8b721f
- Use first release
* Tue Jul 23 2024 Ilya Polyvyanyy <ilia.polyvyanyy@red-soft.ru> - 0.1.0-1.git1127176
- init build with vendor
