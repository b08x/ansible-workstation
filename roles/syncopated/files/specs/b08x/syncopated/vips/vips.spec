# remirepo spec file for vips, from:
#
# Fedora spec file for vips
#
# License: MIT
# http://opensource.org/licenses/MIT
#
# Please preserve changelog entries
#
%global vips_version_base 8.19
%global vips_version %{vips_version_base}.0
%global vips_soname_major 42
#global vips_prever rc3
%global vips_tagver %{vips_version}%{?vips_prever:-%{vips_prever}}

# 2-3 builds needed to get the full stack (im6 only for EL8, EL9)
# --without heif --without im7 --with    im6
# --without heif --without im7 --with    gm
# --with    heif --with    im7
%bcond_with                im6
%bcond_without             im7
%bcond_with                gm

%if 0%{?fedora} || 0%{?rhel} >= 9
%bcond_without             gidocgen
%else
%bcond_with                gidocgen
%endif
%bcond_without             doxygen
%bcond_without             cplusplus
%bcond_without             matio
%bcond_without             libimagequant
%bcond_without             libcgif
%bcond_without             jxl
%bcond_without             tests
%bcond_without             openjpeg2
%bcond_without             libraw

%if 0%{?fedora} >= 43
%bcond_without             libuhdr
%else
%bcond_with                libuhdr
%endif

%if 0%{?fedora} || 0%{?rhel} >= 9
%bcond_without             imath
%else
%bcond_with                imath
%endif

%if 0%{?fedora} || 0%{?rhel} >= 9
%bcond_without             highway
%else
%bcond_with                highway
%endif

%if 0%{?fedora}
%bcond_without             niftic
%else
%bcond_with                niftic
%endif
# libpng preferred over libspng
%bcond_with                libspng

# from fedora/epel repository, or from rpmfusion when enabled (from mock config)
%if 0%{?fedora} || 0%{?rhel} >= 9 || 0%{?_with_rpmfusion:1}
%bcond_without             heif
%else
%bcond_with                heif
%endif

Name:           vips
Version:        %{vips_version}%{?vips_prever:~%{vips_prever}}
Release:        1%{?dist}
Summary:        C/C++ library for processing large images

License:        LGPL-2.1-or-later
URL:            https://www.libvips.org/
Source0:        https://github.com/libvips/libvips/releases/download/v%{vips_tagver}/vips-%{vips_tagver}.tar.xz

BuildRequires:  gcc
BuildRequires:  gcc-c++
# see https://github.com/libvips/libvips/issues/4558
BuildRequires:  meson >= 0.58
BuildRequires:  pkgconfig
BuildRequires:  gettext
BuildRequires:  pkgconfig(glib-2.0)
BuildRequires:  pkgconfig(expat)
BuildRequires:  pkgconfig(fftw3)
BuildRequires:  pkgconfig(gobject-introspection-1.0)
%if %{with highway}
BuildRequires:  pkgconfig(libhwy) >= 1.0.5
%else
BuildRequires:  pkgconfig(orc-0.4) >= 0.4.11
%endif
BuildRequires:  pkgconfig(lcms2)
BuildRequires:  pkgconfig(OpenEXR) >= 1.2.2
%if %{with imath}
BuildRequires:  pkgconfig(Imath)
%endif
%if %{with matio}
BuildRequires:  pkgconfig(matio)
%endif
BuildRequires:  pkgconfig(cfitsio)
BuildRequires:  pkgconfig(pangoft2) >= 1.38.0
BuildRequires:  pkgconfig(zlib)
BuildRequires:  pkgconfig(libtiff-4)
# Ensure we use libwebp7 on EL-7
# upstream requires 0.6
BuildRequires:  pkgconfig(libwebp) > 1
BuildRequires:  pkgconfig(libexif)
BuildRequires:  pkgconfig(libarchive) >= 3.2.0
BuildRequires:  pkgconfig(librsvg-2.0) >= 2.40.3
BuildRequires:  pkgconfig(libjpeg)
%if %{with libspng}
BuildRequires:  pkgconfig(spng) >= 0.7
%else
BuildRequires:  pkgconfig(libpng) >= 1.4.0
%endif
%if %{with niftic}
BuildRequires:  nifticlib-devel
%endif
%if %{with openjpeg2}
BuildRequires:  pkgconfig(libopenjp2) >= 2.4
%endif
%if %{with libimagequant}
#BuildRequires: pkgconfig(imagequant) TODO only in 2.12+
BuildRequires:  libimagequant-devel
%endif
%if %{with libcgif}
BuildRequires:  pkgconfig(cgif)
%endif
%if %{with libraw}
BuildRequires:  pkgconfig(libraw) >= 0.14
%endif
%if %{with libuhdr}
BuildRequires:  pkgconfig(libuhdr)
%endif
%if %{with tests}
# bc command used in test suite
BuildRequires:  bc
%endif

# Not available as system library
Provides:       bundled(libnsgif)

%if 0%{?fedora} >= 37 || 0%{?rhel} >= 9
Recommends: %{name}-heif
%else
Suggests:   %{name}-heif
%endif
%if 0%{?fedora} >= 38 || 0%{?rhel} >= 10
Recommends: %{name}-magick-im7
%else
# im6 is temporarily recommended for smooth upgrade from 8.10
# user can remove / replace with alternative
Recommends: %{name}-magick-im6
%endif
Recommends: %{name}-openslide
Recommends: %{name}-poppler


%description
VIPS is an image processing library. It is good for very large images
(even larger than the amount of RAM in your machine), and for working
with color.

This package should be installed if you want to use a program compiled
against VIPS.

Additional image formats are supported in additional optional packages:
%if %{with jxl}
* %{name}-jxl
%endif
* %{name}-heif
* %{name}-openslide
* %{name}-poppler
* %{name}-magick-im6 using ImageMagick version 6
* %{name}-magick-im7 using ImageMagick version 7
* %{name}-magick-gm  using GraphicsMagick



%package devel
Summary:    Development files for %{name}
Requires:   %{name}%{?_isa} = %{version}-%{release}
Obsoletes:  vips-full-devel < 8.11

%description devel
The %{name}-devel package contains the header files and
libraries necessary for developing programs using VIPS.


%package tools
Summary:    Command-line tools for %{name}
Requires:   %{name}%{?_isa} = %{version}-%{release}
Obsoletes:  vips-full-tools < 8.11

%description tools
The %{name}-tools package contains command-line tools for working with VIPS.


%package doc
Summary:       Documentation for %{name}
BuildArch:     noarch
%if %{with gidocgen}
BuildRequires: gi-docgen
%endif
%if %{with doxygen}
BuildRequires: doxygen
%endif
Conflicts:     %{name} < %{version}-%{release}, %{name} > %{version}-%{release}
Obsoletes:     vips-full-doc < 8.11

%description doc
The %{name}-doc package contains extensive documentation about VIPS
and its C++ API.


%if %{with jxl}
%package jxl
Summary:       JPEG XL support for %{name}
BuildRequires: pkgconfig(libjxl) >= 0.7
Requires:      %{name}%{?_isa} = %{version}-%{release}
Supplements:   %{name}

%description jxl
The %{name}-jxl package contains the jxl module for VIPS, providing JPEG XL.
%endif

%if %{with heif}
%package heif
Summary:       Heif support for %{name}
BuildRequires: pkgconfig(libheif) >= 1.7.0
%if 0%{?fedora} >= 37 || 0%{?rhel} >= 9
# x265 HEVC encoder from RPMFusion
Recommends:    libheif-freeworld%{?_isa}
%endif
Requires:      %{name}%{?_isa} = %{version}-%{release}
Obsoletes:     vips-full < 8.11

%description heif
The %{name}-heif package contains the heif module for VIPS, providing AVIF
support.
%endif

%package openslide
Summary:       OpenSlide support for %{name}
BuildRequires: pkgconfig(openslide) >= 3.4.0
Requires:      %{name}%{?_isa} = %{version}-%{release}

%description openslide
The %{name}-openslide package contains the OpenSlide module for VIPS.

%package poppler
Summary:       Poppler support for %{name}
BuildRequires: pkgconfig(poppler-glib)
Requires:      %{name}%{?_isa} = %{version}-%{release}

%description poppler
The %{name}-poppler package contains the Poppler module for VIPS.

%if %{with im6}
%package magick-im6
Summary:       Magick support for %{name} using ImageMagick6
BuildRequires: ImageMagick6-devel
Requires:      %{name}%{?_isa} = %{version}-%{release}
%if 0%{?fedora} >= 34 && 0%{?fedora} < 38
Obsoletes:     %{name}-magick         < %{version}-%{release}
%endif
Provides:      %{name}-magick         = %{version}-%{release}
Provides:      %{name}-magick%{?_isa} = %{version}-%{release}
Conflicts:     %{name}-magick-im7
Conflicts:     %{name}-magick-gm

%description magick-im6
The %{name}-magick-im6 package contains the Magick module for VIPS
using ImageMagick version 6.
%endif

%if %{with im7}
%package magick-im7
Summary:       Magick support for %{name} using ImageMagick7
BuildRequires: ImageMagick7-devel
Requires:      %{name}%{?_isa} = %{version}-%{release}
%if 0%{?fedora} >= 38 || 0%{?rhel} >= 10
Obsoletes:     %{name}-magick         < %{version}-%{release}
%endif
Provides:      %{name}-magick         = %{version}-%{release}
Provides:      %{name}-magick%{?_isa} = %{version}-%{release}
Conflicts:     %{name}-magick-im6
Conflicts:     %{name}-magick-gm

%description magick-im7
The %{name}-magick-im7 package contains the Magick module for VIPS
using ImageMagick version 7.
%endif

%if %{with gm}
%package magick-gm
Summary:       Magick support for %{name} using GraphicsMagick
BuildRequires: GraphicsMagick-devel
Requires:      %{name}%{?_isa} = %{version}-%{release}
Provides:      %{name}-magick         = %{version}-%{release}
Provides:      %{name}-magick%{?_isa} = %{version}-%{release}
Conflicts:     %{name}-magick-im6
Conflicts:     %{name}-magick-im7

%description magick-gm
The %{name}-magick-gm contains the Magick module for VIPS
using GraphicsMagick.
%endif


%prep
%if %{with gm}
%if %{with im7}
: Cannot enable GraphicsMagick and ImageMagick7
exit 1
%endif
%if %{with im6}
: Cannot enable GraphicsMagick and ImageMagick6
exit 1
%endif
%endif

%setup -q -n vips-%{vips_version}

cat << 'EOF' | tee DOC_README

%if %{with gidocgen} || %{with doxygen}
==== Local Documentation ====

%endif
%if %{with gidocgen}
API reference and tools documentation

	/usr/share/doc/vips/index.html

%endif
%if %{with doxygen}
C++ API documentation

	/usr/share/doc/vips-cpp/html/index.html

%endif
==== Online Documentation ====

API reference and tools documentation

	https://www.libvips.org/API/%{vips_version_base}/

C++ API documentation

	https://www.libvips.org/API/%{vips_version_base}/cpp/

EOF


%build
# Upstream recommends enabling auto-vectorization of inner loops:
# https://github.com/libvips/libvips/pull/212#issuecomment-68177930
export CFLAGS="%{optflags} -ftree-vectorize"
export CXXFLAGS="%{optflags} -ftree-vectorize"
# TODO remove `-Dnifti-prefix-dir=/usr`:
# https://github.com/libvips/libvips/pull/2882#issuecomment-1165686117
# https://bugzilla.redhat.com/2099283
# TODO remove `-Dmatio=disabled`:
# https://bugzilla.redhat.com/2034536
%meson \
%if 0%{?rhel} >= 10
    -Dmatio=disabled \
%endif
%if %{without heif}
    -Dheif=disabled \
%endif
%if %{without libimagequant}
    -Dimagequant=disabled \
    -Dquantizr=disabled \
%endif
%if %{without libcgif}
    -Dcgif=disabled \
%endif
%if %{without openjpeg2}
    -Dopenjpeg=disabled \
%endif
%if %{without libspng}
    -Dspng=disabled \
%endif
%if %{without jxl}
    -Djpeg-xl=disabled \
%endif
%if %{without niftic}
    -Dnifti=disabled \
%else
    -Dnifti-prefix-dir=/usr \
%endif
%if %{with doxygen}
    -Dcpp-docs=true \
%endif
%if %{with gidocgen}
    -Ddocs=true \
%endif
%if %{with cplusplus}
    -Dcplusplus=true \
%else
    -Dcplusplus=false \
%endif
%if %{with gm}
    -Dmagick-package=GraphicsMagick \
%endif
%if %{with highway}
    -Dhighway=enabled \
%else
    -Dhighway=disabled \
%endif
%if %{with libraw}
    -Draw=enabled \
%else
    -Draw=disabled \
%endif
%if %{with libuhdr}
    -Duhdr=enabled \
%else
    -Duhdr=disabled \
%endif
    -Dpdfium=disabled \
    %{nil}

%meson_build

%install
%meson_install

# locale stuff
%find_lang vips%{vips_version_base}


%if %{with tests}
%check
%meson_test
%endif


%files -f vips%{vips_version_base}.lang
%doc ChangeLog README.md
%license LICENSE
%{_libdir}/*.so.%{vips_soname_major}*
%{_libdir}/girepository-1.0
%dir %{_libdir}/vips-modules-%{vips_version_base}


%files devel
%{_includedir}/vips
%{_libdir}/*.so
%{_libdir}/pkgconfig/*
%{_datadir}/gir-1.0


%files tools
%{_bindir}/*
%{_mandir}/man1/*


%files doc
%license LICENSE
%doc DOC_README
%if %{with gidocgen}
%{_docdir}/vips
%endif
%if %{with doxygen}
%{_docdir}/vips-cpp
%endif

%files openslide
%{_libdir}/vips-modules-%{vips_version_base}/vips-openslide.so

%files poppler
%{_libdir}/vips-modules-%{vips_version_base}/vips-poppler.so

%if %{with jxl}
%files jxl
%{_libdir}/vips-modules-%{vips_version_base}/vips-jxl.so
%endif

%if %{with heif}
%files heif
%{_libdir}/vips-modules-%{vips_version_base}/vips-heif.so
%endif

%if %{with im6}
%files magick-im6
%{_libdir}/vips-modules-%{vips_version_base}/vips-magick.so
%endif

%if %{with im7}
%files magick-im7
%{_libdir}/vips-modules-%{vips_version_base}/vips-magick.so
%endif

%if %{with gm}
%files magick-gm
%{_libdir}/vips-modules-%{vips_version_base}/vips-magick.so
%endif


%changelog
* Sat Dec 12 2026 Robert Pannick <rwpannick@gmail.com> - 8.19.0-1
- update to 8.19.0
- raise libarchive min version to 3.2.0, libpng to 1.4.0, pangoft2 to 1.38.0

* Wed Sep 30 2026 Remi Collet <remi@remirepo.net> - 8.18.7-1
- update to 8.18.7

* Wed Aug 26 2026 Remi Collet <remi@remirepo.net> - 8.18.6-1
- update to 8.18.6

* Tue Aug  4 2026 Remi Collet <remi@remirepo.net> - 8.18.5-1
- update to 8.18.5

* Mon Jul  6 2026 Remi Collet <remi@remirepo.net> - 8.18.4-1
- update to 8.18.4

* Tue Jun 23 2026 Remi Collet <remi@remirepo.net> - 8.18.3-3
- fedora rebuild

* Wed Jun 10 2026 Remi Collet <remi@remirepo.net> - 8.18.3-1
- update to 8.18.3

* Sat May  9 2026 Remi Collet <remi@remirepo.net> - 8.18.2-2
- F44: rebuild for new libRaw

* Wed Apr  1 2026 Remi Collet <remi@remirepo.net> - 8.18.2-1
- update to 8.18.2

* Wed Mar 18 2026 Remi Collet <remi@remirepo.net> - 8.18.1-1
- update to 8.18.1
- enable UHDR support on Fedora 43+

* Fri Feb 13 2026 Remi Collet <remi@remirepo.net> - 8.18.0-2
- add upstream patch fixing build with GCC 16

* Wed Dec 17 2025 Remi Collet <remi@remirepo.net> - 8.18.0-1
- update to 8.18.0

* Wed Dec 10 2025 Remi Collet <remi@remirepo.net> - 8.18.0~rc3-1
- update to 8.18.0-rc3

* Wed Dec 10 2025 Remi Collet <remi@remirepo.net> - 8.18.0~rc2-2
- add upstream fix for libraw < 0.21
- add upstream fix for GraphicsMagick

* Tue Dec  9 2025 Remi Collet <remi@remirepo.net> - 8.18.0~rc2-1
- update to 8.18.0-rc2
- switch from libspng to libpng (preferred upstream)
- disable new uhdr feature (lack of libuhdr)
- enable new raw feature (LibRaw), excepted on EL-8
- open https://github.com/libvips/libvips/issues/4795 build failure for dcrawload.c
- open https://github.com/libvips/libvips/issues/4796 build failure with GraphicsMagick
- open https://github.com/libvips/libvips/issues/4797 build failure without libuhdr

* Tue Nov  4 2025 Remi Collet <remi@remirepo.net> - 8.17.3-1
- update to 8.17.3

* Mon Sep 15 2025 Remi Collet <remi@remirepo.net> - 8.17.2-1
- update to 8.17.2

* Tue Jul  8 2025 Remi Collet <remi@remirepo.net> - 8.17.1-1
- update to 8.17.1

* Fri Jun  6 2025 Remi Collet <remi@remirepo.net> - 8.17.0-2
- EL-8: enable openjpeg2

* Fri Jun  6 2025 Remi Collet <remi@remirepo.net> - 8.17.0-1
- update to 8.17.0
- raise dependency on libjxl 0.7.0
- raise dependency on libopenslide 3.4.0
- raise dependency on libheif 1.7.0
- switch to gi-docgen for API documentation

* Thu Mar 13 2025 Remi Collet <remi@remirepo.net> - 8.16.1-1
- update to 8.16.1

* Mon Oct 28 2024 Remi Collet <remi@remirepo.net> - 8.16.0-1
- update to 8.16.0

* Mon Oct 21 2024 Remi Collet <remi@remirepo.net> - 8.16.0~rc2-1
- update to 8.16.0-rc2

* Fri Oct 11 2024 Remi Collet <remi@remirepo.net> - 8.16.0~rc1-1
- update to 8.16.0-rc1
- open https://github.com/libvips/libvips/issues/4192
  Build failure with libheif 1.7.0 (EL-8)

* Mon Oct  7 2024 Remi Collet <remi@remirepo.net> - 8.15.5~rc1-1
- update to 8.15.5-rc1
- re-add libvips-cpp

* Thu Oct  3 2024 Remi Collet <remi@remirepo.net> - 8.15.4-1
- update to 8.15.4
- remove libvips-cpp (C++ library) which have no stable ABI

* Mon Aug 12 2024 Remi Collet <remi@remirepo.net> - 8.15.3-1
- update to 8.15.3

* Wed Mar 13 2024 Remi Collet <remi@remirepo.net> - 8.15.2-1
- update to 8.15.2

* Mon Jan  8 2024 Remi Collet <remi@remirepo.net> - 8.15.1-2
- add weak dependency on libheif-freeworld from RPMFusion (Fedora and EL-9)

* Tue Dec 19 2023 Remi Collet <remi@remirepo.net> - 8.15.1-1
- update to 8.15.1

* Mon Nov 13 2023 Remi Collet <remi@remirepo.net> - 8.15.0-1
- update to 8.15.0

* Mon Nov  6 2023 Remi Collet <remi@remirepo.net> - 8.15.0~rc2-1
- update to 8.15.0rc2
- drop patch merged upstream

* Thu Oct 19 2023 Remi Collet <remi@remirepo.net> - 8.15.0~rc1-1
- update to 8.15.0rc1
- use libhwy instead of liborc on Fedora and EL-9
- use libarchive instead of libgsf
- open https://github.com/libvips/libvips/pull/3722
  Revert "raise librsvg minver to 2.48

* Tue Sep 19 2023 Remi Collet <remi@remirepo.net> - 8.14.5-1
- update to 8.14.5

* Thu Aug 17 2023 Remi Collet <remi@remirepo.net> - 8.14.4-1
- update to 8.14.4

* Fri Jul 21 2023 Remi Collet <remi@remirepo.net> - 8.14.3-1
- update to 8.14.3

* Tue Mar 21 2023 Remi Collet <remi@remirepo.net> - 8.14.2-1
- update to 8.14.2

* Mon Jan  9 2023 Remi Collet <remi@remirepo.net> - 8.14.1-1
- update to 8.14.1

* Mon Jan  2 2023 Remi Collet <remi@remirepo.net> - 8.14.0-1
- update to 8.14.0
- open https://github.com/libvips/libvips/issues/3254 ABI/API compat
- open https://github.com/libvips/libvips/issues/3255 @VIPS_VERSION@ in doc
- add https://github.com/libvips/libvips/issues/2879#issuecomment-1368742798
  8.14.0 is no more buildable on EL-7

* Wed Dec 28 2022 Kleis Auke Wolthuizen <info@kleisauke.nl> - 8.14.0~rc1-1
- Update to 8.14.0-rc1
- Migrate build to Meson
- Remove gtk-doc docs from vips-devel

* Mon Nov 21 2022 Remi Collet <remi@remirepo.net> - 8.13.3-2
- EL-9 rebuild for new libjxl

* Wed Nov  2 2022 Remi Collet <remi@remirepo.net> - 8.13.3-1
- update to 8.13.3

* Thu Sep 29 2022 Remi Collet <remi@remirepo.net> - 8.13.2-1
- update to 8.13.2

* Sun Sep  4 2022 Remi Collet <remi@remirepo.net> - 8.13.1-1
- update to 8.13.1

* Fri Jul 22 2022 Remi Collet <remi@remirepo.net> - 8.13.0-1
- update to 8.13.0

* Tue Jul 12 2022 Remi Collet <remi@remirepo.net> - 8.13.0~rc2-1
- update to 8.13.0rc2

* Mon Jun 20 2022 Remi Collet <remi@remirepo.net> - 8.13.0~rc1-2
- fix EL-7 build using upstream fix
  but see https://github.com/libvips/libvips/issues/2878#issuecomment-1160380569

* Mon Jun 20 2022 Remi Collet <remi@remirepo.net> - 8.13.0~rc1-1
- update to 8.13.0rc1
- Enable openjpeg2 usage on RHEL >= 9
- Increase minimum required version of libspng to 0.7 for PNG write support
- Remove libpng in favor of libspng (if possible)
- Remove dependency on deprecated gthread-2.0
- open https://github.com/libvips/libvips/issues/2878 broken build on EL-7
- open https://github.com/libvips/libvips/issues/2877 libniftiio detection
- open https://github.com/libvips/libvips/issues/2876 unusable archive
- open https://github.com/libvips/libvips/issues/2879 please keep autotools

* Mon Apr 25 2022 Remi Collet <remi@remirepo.net> - 8.12.2-2
- rebuild using libheif

* Tue Jan 25 2022 Remi Collet <remi@remirepo.net> - 8.12.2-1
- update to 8.12.2

* Wed Dec  1 2021 Remi Collet <remi@remirepo.net> - 8.12.1-2
- rebuild for new libjxl

* Thu Nov 25 2021 Remi Collet <remi@remirepo.net> - 8.12.1-1
- update to 8.12.1

* Sat Nov 20 2021 Remi Collet <remi@remirepo.net> - 8.12.0-1
- update to 8.12.0
- re-enable libjxl usage

* Mon Nov 15 2021 Remi Collet <remi@remirepo.net> - 8.12.0~rc1-1
- update to 8.12.0rc1
- enable libcgif usage
- disable libjxl usage
- open https://github.com/libvips/libvips/pull/2538
  fails if library is requested and missing
- open https://github.com/libvips/libvips/pull/2539
  allow libjxl 0.5

* Fri Nov  5 2021 Remi Collet <remi@remirepo.net> - 8.11.4-2
- EL-9 build

* Fri Sep 24 2021 Remi Collet <remi@remirepo.net> - 8.11.4-1
- update to 8.11.4

* Fri Sep  3 2021 Remi Collet <remi@remirepo.net> - 8.11.3-2
- add Jxl support
- build with ImageMagick7 by default

* Wed Aug 25 2021 Remi Collet <remi@remirepo.net> - 8.11.3-1
- update to 8.11.3

* Mon Jul  5 2021 Remi Collet <remi@remirepo.net> - 8.11.2-2
- rebuild with latest changes from Fedora

* Mon Jul 05 2021 Benjamin Gilbert <bgilbert@backtick.net> - 8.11.2-2
- Add doxygen C++ docs to vips-devel
- Use arch-specific Requires in plugin subpackages
- Provide bundled(libnsgif)
- Drop some redundant version restrictions

* Sun Jul  4 2021 Remi Collet <remi@remirepo.net> - 8.11.2-1
- update to 8.11.2
- drop patch merged (and improved) upstream

* Tue Jun 15 2021 Remi Collet <remi@remirepo.net> - 8.11.1-1
- update to 8.11.1

* Tue Jun 15 2021 Remi Collet <remi@remirepo.net> - 8.11.0-1.2
- test build for fix for bad prefix guess from
  https://github.com/libvips/libvips/pull/2308
- only use openjpeg2 >= 2.4 (Fedora >= 34)

* Tue Jun 15 2021 Remi Collet <remi@remirepo.net> - 8.11.0-1.1
- test build using openjpeg2 2.3
- open https://github.com/libvips/libvips/pull/2305 allow libopenjp2 2.3
- use nifticlib on Fedora

* Thu Jun 10 2021 Remi Collet <remi@remirepo.net> - 8.11.0-1
- update to 8.11.0

* Sat Jun  5 2021 Remi Collet <remi@remirepo.net> - 8.11.0~rc1-1
- update to 8.11.0rc1
- split modules in sub-packages

* Tue Apr  6 2021 Remi Collet <remi@remirepo.net> - 8.10.6-3
- rebuild for new matio (Fedora 32 to 34)

* Wed Mar 24 2021 Remi Collet <remi@remirepo.net> - 8.10.6-1
- update to 8.10.6

* Tue Mar  9 2021 Remi Collet <remi@remirepo.net> - 8.10.6~beta2-1
- update to 8.10.6-beta2

* Mon Mar  8 2021 Remi Collet <remi@remirepo.net> - 8.10.6~beta-1
- update to 8.10.6-beta

* Mon Feb 22 2021 Remi Collet <remi@remirepo.net> - 8.10.5-3
- build against ImageMagick6 and new soname

* Sun Dec 20 2020 Remi Collet <remi@remirepo.net> - 8.10.5-1
- update to 8.10.5

* Mon Dec 14 2020 Remi Collet <remi@remirepo.net> - 8.10.4-3
- enable libspng usage on Fedora

* Mon Dec 14 2020 Remi Collet <remi@remirepo.net> - 8.10.4-1
- update to 8.10.4

* Sun Dec 13 2020 Remi Collet <remi@remirepo.net> - 8.10.3-1
- update to 8.10.3

* Tue Oct 13 2020 Remi Collet <remi@remirepo.net> - 8.10.2-1
- update to 8.10.2

* Fri Sep  4 2020 Remi Collet <remi@remirepo.net> - 8.10.1-1
- update to 8.10.1

* Wed Aug 19 2020 Remi Collet <remi@remirepo.net> - 8.10.0-2
- rebuild for matio 1.5.17 in EPEL-7

* Mon Aug 10 2020 Remi Collet <remi@remirepo.net> - 8.10.0-1
- update to 8.10.0

* Thu Jul 16 2020 Remi Collet <remi@remirepo.net> - 8.10.0~rc1-1
- update to 8.10.0-rc1

* Tue Apr 21 2020 Remi Collet <remi@remirepo.net> - 8.9.2-1
- update to 8.9.2

* Tue Apr 21 2020 Remi Collet <remi@remirepo.net> - 8.9.1-3
- build against ImageMagick on EL-7

* Tue Jan 28 2020 Remi Collet <remi@remirepo.net> - 8.9.1-1
- update to 8.9.1
- ensure vips-devel pull right ImageMagick-devel version
  https://github.com/remicollet/remirepo/issues/134

* Wed Jan  8 2020 Remi Collet <remi@remirepo.net> - 8.9.0-1
- update to 8.9.0

* Fri Jan  3 2020 Remi Collet <remi@remirepo.net> - 8.9.0~rc4-1
- update to 8.9.0-rc4
- open https://github.com/libvips/libvips/issues/1513
  ABI compatibility with 8.8.0

* Fri Dec  6 2019 Remi Collet <remi@remirepo.net> - 8.8.4-1
- update to 8.8.4

* Tue Oct  1 2019 Remi Collet <remi@remirepo.net> - 8.8.3-3
- rebuild with matio / hdf5 fom EPEL

* Tue Sep 17 2019 Remi Collet <remi@remirepo.net> - 8.8.3-1
- update to 8.8.3

* Fri Aug 30 2019 Remi Collet <remi@remirepo.net> - 8.8.2-1
- update to 8.8.2

* Mon Jul  8 2019 Remi Collet <remi@remirepo.net> - 8.8.1-1
- update to 8.8.1

* Wed May 22 2019 Remi Collet <remi@remirepo.net> - 8.8.0-1
- update to 8.8.0

* Thu May 16 2019 Remi Collet <remi@remirepo.net> - 8.8.0~rc3-1
- update to 8.8.0-rc3

* Thu May  9 2019 Remi Collet <remi@remirepo.net> - 8.8.0~rc2-1
- update to 8.8.0-rc2

* Mon May  6 2019 Remi Collet <remi@remirepo.net> - 8.8.0~rc1-1
- update to 8.8.0-rc1
- drop libvipsCC
- drop python support

* Mon Mar 18 2019 Remi Collet <remi@remirepo.net> - 8.7.4-2
- rebuild using libwebp7

* Fri Jan 18 2019 Remi Collet <remi@remirepo.net> - 8.7.4-1
- update to 8.7.4

* Fri Jan  4 2019 Remi Collet <remi@remirepo.net> - 8.7.3-1
- update to 8.7.3

* Wed Dec 19 2018 Remi Collet <remi@remirepo.net> - 8.7.2-1
- update to 8.7.2
- rename vips-python to python2-vips
- rename vips-python3 to python3-vips
- drop python2 on F30 and EL8

* Tue Dec 18 2018 Remi Collet <remi@remirepo.net> - 8.7.0-3
- fix URL and sources (from jcupitt to libvips)
- requires pkgconfig(libjpeg) instead of libjpeg-turbo-devel

* Tue Dec  4 2018 Remi Collet <remi@remirepo.net> - 8.7.0-2
- EL-8 build

* Thu Sep 20 2018 Remi Collet <remi@remirepo.net> - 8.7.0-1
- update to 8.7.0

* Thu Aug 30 2018 Remi Collet <remi@remirepo.net> - 8.7.0~rc3-1
- update to 8.7.0~rc3

* Mon Aug 27 2018 Remi Collet <remi@remirepo.net> - 8.7.0~rc2-1
- update to 8.7.0~rc2

* Thu Jul 26 2018 Remi Collet <remi@remirepo.net> - 8.6.5-1
- update to 8.6.5

* Thu Jun 14 2018 Remi Collet <remi@remirepo.net> - 8.6.4-1
- Update to 8.6.4

* Wed Jun 13 2018 Remi Collet <remi@remirepo.net> - 8.6.3-3
- rebuild against ImageMagick6 (6.9.10-0)

* Tue May 29 2018 Remi Collet <remi@remirepo.net> - 8.6.3-2
- rebuild against ImageMagick6 new soname (6.9.9-47)

* Fri Mar  9 2018 Remi Collet <remi@remirepo.net> - 8.6.3-1
- Update to 8.6.3

* Thu Feb  1 2018 Remi Collet <remi@remirepo.net> - 8.6.2-1
- Update to 8.6.2

* Fri Jan 12 2018 Remi Collet <remi@remirepo.net> - 8.6.1-1
- Update to 8.6.1
- open https://github.com/jcupitt/libvips/issues/854

* Fri Dec  8 2017 Remi Collet <remi@remirepo.net> - 8.6.0-1
- Update to 8.6.0

* Wed Oct 11 2017 Remi Collet <remi@remirepo.net> - 8.5.9-1
- Update to 8.5.9

* Mon Oct  2 2017 Remi Collet <remi@remirepo.net> - 8.6.0~alpha5-1
- update to 8.6.0-alpha5

* Mon Sep 11 2017 Remi Collet <remi@remirepo.net> - 8.6.0~alpha4-1
- update to 8.6.0-alpha4

* Fri Sep  8 2017 Remi Collet <remi@remirepo.net> - 8.6.0~alpha3-1
- update to 8.6.0-alpha3

* Thu Sep  7 2017 Remi Collet <remi@remirepo.net> - 8.6.0~alpha2-1
- update to 8.6.0-alpha2

* Wed Sep  6 2017 Remi Collet <remi@remirepo.net> - 8.5.8-4
- rebuild using ImageMagick on F27+

* Fri Aug 25 2017 Remi Collet <remi@remirepo.net> - 8.5.8-3
- rebuild using ImageMagick on F25+

* Tue Aug 22 2017 Remi Collet <remi@remirepo.net> - 8.5.8-2
- F27 rebuild

* Tue Aug 22 2017 Remi Collet <remi@remirepo.net> - 8.5.8-1
- Update to 8.5.8

* Sat Aug  5 2017 Remi Collet <remi@remirepo.net> - 8.5.7-2
- rebuild against ImageMagick6 new soname (6.9.9-5)

* Wed Aug  2 2017 Remi Collet <remi@remirepo.net> - 8.5.7-1
- Update to 8.5.7

* Thu Jun  8 2017 Remi Collet <remi@remirepo.net> - 8.5.6-1
- Update to 8.5.6

* Mon May 15 2017 Remi Collet <remi@remirepo.net> - 8.5.5-1
- Update to 8.5.5

* Sun Apr 23 2017 Remi Collet <remi@remirepo.net> - 8.5.4-1
- Update to 8.5.4

* Fri Apr 21 2017 Remi Collet <remi@remirepo.net> - 8.5.3-1
- update to 8.5.3

* Mon Apr 10 2017 Remi Collet <remi@remirepo.net> - 8.5.2-1
- update to 8.5.2
- new site http://jcupitt.github.io/libvips/
- drop dependency on libxml2
- add dependency on expat

* Sun Jan 29 2017 Remi Collet <remi@remirepo.net> - 8.4.4-4
- rebuild against ImageMagick6 new soname (6.9.7-6)

* Mon Dec 12 2016 Remi Collet <remi@remirepo.net> - 8.4.4-3
- rebuild against ImageMagick6

* Tue Dec  6 2016 Remi Collet <remi@remirepo.net> - 8.4.4-2
- ensure ImageMagick v6 is used

* Thu Nov 24 2016 Remi Collet <remi@remirepo.net> - 8.4.4-1
- backport for repo repository
- disable python3 and doc sub-package

* Sun Nov 13 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.4.4-1
- New release

* Thu Oct 13 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.4.2-1
- New release

* Sun Sep 25 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.4.1-1
- New release

* Sat Aug 06 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.3.3-1
- New release

* Tue Jul 19 2016 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 8.3.1-3
- https://fedoraproject.org/wiki/Changes/Automatic_Provides_for_Python_RPM_Packages

* Tue Jul 05 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.3.1-2
- Rebuilt for matio 1.5.7

* Tue May 10 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.3.1-1
- New release
- Verify that wrapper script name matches base version

* Thu Apr 14 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.3.0-1
- New release
- Add giflib, librsvg2, poppler-glib dependencies

* Mon Mar 28 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.2.3-1
- New release

* Sun Feb 21 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.2.2-3
- BuildRequire gcc-c++ per new policy

* Fri Feb 05 2016 Fedora Release Engineering <releng@fedoraproject.org> - 8.2.2-2
- Rebuilt for https://fedoraproject.org/wiki/Fedora_24_Mass_Rebuild

* Tue Jan 26 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.2.2-1
- New release

* Thu Jan 21 2016 Orion Poplawski <orion@cora.nwra.com> - 8.2.1-2
- Rebuild for hdf5 1.8.16

* Mon Jan 11 2016 Benjamin Gilbert <bgilbert@backtick.net> - 8.2.1-1
- New release

* Mon Dec 28 2015 Igor Gnatenko <i.gnatenko.brain@gmail.com> - 8.1.1-3
- Rebuilt for libwebp soname bump

* Tue Nov 10 2015 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 8.1.1-2
- Rebuilt for https://fedoraproject.org/wiki/Changes/python3.5

* Sun Oct 18 2015 Benjamin Gilbert <bgilbert@backtick.net> - 8.1.1-1
- New release
- Update to new Python guidelines

* Fri Jun 19 2015 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 8.0.2-3
- Rebuilt for https://fedoraproject.org/wiki/Fedora_23_Mass_Rebuild

* Sun May 17 2015 Orion Poplawski <orion@cora.nwra.com> - 8.0.2-2
- Rebuild for hdf5 1.8.15

* Wed May 06 2015 Benjamin Gilbert <bgilbert@backtick.net> - 8.0.2-1
- New release

* Sat May 02 2015 Kalev Lember <kalevlember@gmail.com> - 7.42.3-2
- Rebuilt for GCC 5 C++11 ABI change

* Sat Feb 14 2015 Benjamin Gilbert <bgilbert@backtick.net> - 7.42.3-1
- New release

* Thu Feb 05 2015 Benjamin Gilbert <bgilbert@backtick.net> - 7.42.2-1
- New release
- Move license files to %%license

* Wed Jan 07 2015 Orion Poplawski <orion@cora.nwra.com> - 7.42.1-2
- Rebuild for hdf5 1.8.14

* Sun Dec 28 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.42.1-1
- New release
- Package new Python bindings
- Build with auto-vectorization

* Tue Nov 25 2014 Rex Dieter <rdieter@fedoraproject.org> 7.40.11-2
- rebuild (openexr)

* Wed Nov 05 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.11-1
- New release

* Thu Sep 25 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.9-1
- New release

* Fri Aug 22 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.6-1
- New release

* Mon Aug 18 2014 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.40.5-2
- Rebuilt for https://fedoraproject.org/wiki/Fedora_21_22_Mass_Rebuild

* Tue Aug 12 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.5-1
- New release

* Sat Jul 26 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.4-1
- New release

* Tue Jul 22 2014 Kalev Lember <kalevlember@gmail.com> - 7.40.3-2
- Rebuilt for gobject-introspection 1.41.4

* Tue Jul 08 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.3-1
- New release

* Sun Jun 29 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.40.2-1
- New release
- Add libgsf dependency
- Fix version string consistency across architectures
- Use macros for package and soname versions

* Sun Jun 22 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.38.6-1
- New release

* Sun Jun 08 2014 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.38.5-3
- Rebuilt for https://fedoraproject.org/wiki/Fedora_21_Mass_Rebuild

* Mon Mar 31 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.38.5-2
- Rebuild for ImageMagick

* Wed Mar 26 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.38.5-1
- New release

* Tue Jan 21 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.38.1-1
- New release

* Thu Jan 09 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.36.5-3
- Rebuild for cfitsio

* Thu Jan 02 2014 Benjamin Gilbert <bgilbert@backtick.net> - 7.36.5-2
- Rebuild for libwebp

* Mon Dec 23 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.36.5-1
- New release

* Thu Nov 28 2013 Rex Dieter <rdieter@fedoraproject.org> 7.36.3-2
- rebuild (openexr)

* Wed Nov 13 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.36.3-1
- New release
- BuildRequire libwebp

* Sat Oct 05 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.36.0-1
- New release

* Tue Sep 10 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.34.2-2
- Rebuild for ilmbase 2.0

* Tue Aug 06 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.34.2-1
- New release
- Update -devel description: there are no man pages anymore

* Sun Aug 04 2013 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.34.0-3
- Rebuilt for https://fedoraproject.org/wiki/Fedora_20_Mass_Rebuild

* Thu Jul 11 2013 Orion Poplawski <orion@cora.nwra.com> - 7.34.0-2
- Rebuild for cfitsio 3.350

* Sat Jun 29 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.34.0-1
- New release

* Fri Jun 28 2013 Kalev Lember <kalevlember@gmail.com> - 7.32.4-2
- Rebuilt with libpng 1.6

* Thu Jun 13 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.32.4-1
- New release

* Thu May 16 2013 Orion Poplawski <orion@cora.nwra.com> - 7.32.3-2
- Rebuild for hdf5 1.8.11

* Fri Apr 26 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.32.3-1
- New release

* Thu Mar 21 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.32.1-1
- New release

* Thu Mar 21 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.32.0-4
- Rebuild for cfitsio

* Sun Mar 17 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.32.0-3
- Rebuild for ImageMagick

* Sun Mar 10 2013 Rex Dieter <rdieter@fedoraproject.org> 7.32.0-2
- rebuild (OpenEXR)

* Thu Mar 07 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.32.0-1
- New release
- Stop setting rpath on 64-bit builds

* Fri Feb 15 2013 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.30.7-3
- Rebuilt for https://fedoraproject.org/wiki/Fedora_19_Mass_Rebuild

* Mon Jan 21 2013 Adam Tkac <atkac redhat com> - 7.30.7-2
- rebuild due to "jpeg8-ABI" feature drop

* Thu Jan 17 2013 Benjamin Gilbert <bgilbert@backtick.net> - 7.30.7-1
- New release
- Modify %%files glob to catch accidental soname bumps
- Update BuildRequires

* Wed Nov 14 2012 Benjamin Gilbert <bgilbert@backtick.net> - 7.30.5-1
- New release

* Mon Oct 15 2012 Benjamin Gilbert <bgilbert@backtick.net> - 7.30.3-1
- New release
- Enable gobject introspection
- Add versioned dependency on base package
- Minor specfile cleanups

* Sun Jul 22 2012 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.28.2-3
- Rebuilt for https://fedoraproject.org/wiki/Fedora_18_Mass_Rebuild

* Thu Jun 07 2012 Adam Jackson <ajax@redhat.com> 7.28.2-2
- Rebuild for new libmatio

* Fri Apr 13 2012 Adam Goode <adam@spicenitz.org> - 7.28.2-1
- New upstream release
   * libvips rewrite
   * OpenSlide support
   * better jpeg, png, tiff support
   * sequential mode read
   * operation cache

* Mon Jan 16 2012 Adam Goode <adam@spicenitz.org> - 7.26.7-1
- New upstream release
   * Minor fixes, mostly with reading and writing

* Sat Jan 14 2012 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.26.3-3
- Rebuilt for https://fedoraproject.org/wiki/Fedora_17_Mass_Rebuild

* Tue Dec 06 2011 Adam Jackson <ajax@redhat.com> - 7.26.3-2
- Rebuild for new libpng

* Sat Sep  3 2011 Adam Goode <adam@spicenitz.org> - 7.26.3-1
- New upstream release
   * More permissive operators
   * Better TIFF, JPEG, PNG, FITS support
   * VIPS rewrite!

* Fri Aug 12 2011 Adam Goode <adam@spicenitz.org> - 7.24.7-2
- Clean up Requires and BuildRequires

* Wed Aug 10 2011 Adam Goode <adam@spicenitz.org> - 7.24.7-1
- New upstream release

* Mon Feb 14 2011 Adam Goode <adam@spicenitz.org> - 7.24.2-1
- New upstream release
   * Run-time code generation, for 4x speedup in some operations
   * Open via disc mode, saving memory
   * FITS supported
   * Improved TIFF and JPEG load

* Mon Feb 07 2011 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.22.2-4
- Rebuilt for https://fedoraproject.org/wiki/Fedora_15_Mass_Rebuild

* Tue Oct 05 2010 jkeating - 7.22.2-1.2
- Rebuilt for gcc bug 634757

* Wed Sep 29 2010 jkeating - 7.22.2-3
- Rebuilt for gcc bug 634757

* Mon Sep 20 2010 Tom "spot" Callaway <tcallawa@redhat.com> - 7.22.2-2
- rebuild against ImageMagick

* Fri Sep 17 2010 Rex Dieter <rdieter@fedoraproject.org> - 7.22.2-1.1
- rebuild (ImageMagick)

* Fri Aug  6 2010 Adam Goode <adam@spicenitz.org> - 7.22.2-1
- New upstream release (a few minor fixes)

* Tue Jul 27 2010 Adam Goode <adam@spicenitz.org> - 7.22.1-2
- Add COPYING to doc subpackage

* Tue Jul 27 2010 Adam Goode <adam@spicenitz.org> - 7.22.1-1
- New upstream release
   + More revision of VIPS library
   + New threading system
   + New command-line program, vipsthumbnail
   + Improved interpolators
   + German translation
   + PFM (portable float map) image format read and write
   + Much lower VM use with many small images open
   + Rewritten flood-fill

* Thu Jul 22 2010 David Malcolm <dmalcolm@redhat.com> - 7.20.7-4
- Rebuilt for https://fedoraproject.org/wiki/Features/Python_2.7/MassRebuild

* Tue Jun 15 2010 Adam Goode <adam@spicenitz.org> - 7.20.7-3
- Don't require gtk-doc anymore (resolves #604421)

* Sun Mar  7 2010 Adam Goode <adam@spicenitz.org> - 7.20.7-2
- Rebuild for imagemagick soname change
- Remove some old RPM stuff

* Tue Feb  2 2010 Adam Goode <adam@spicenitz.org> - 7.20.7-1
- New upstream release
   + C++ and Python bindings now have support for deprecated functions
   + Bugfixes for YCbCr JPEG TIFF files

* Wed Jan  6 2010 Adam Goode <adam@spicenitz.org> - 7.20.6-1
- New upstream release
   + About half of the VIPS library has been revised
   + Now using gtk-doc
   + Better image file support
   + MATLAB file read supported
   + New interpolation system
   + Support for Radiance files

* Fri Sep  4 2009 Milos Jakubicek <xjakub@fi.muni.cz> - 7.18.2-1
- Update to 7.18.2 to sync with fixed nip2 FTBFS.

* Sun Jul 26 2009 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.16.4-4
- Rebuilt for https://fedoraproject.org/wiki/Fedora_12_Mass_Rebuild

* Tue Mar 10 2009 Adam Goode <adam@spicenitz.org> - 7.16.4-3
- Rebuild for ImageMagick soname change

* Wed Feb 25 2009 Fedora Release Engineering <rel-eng@lists.fedoraproject.org> - 7.16.4-2
- Rebuilt for https://fedoraproject.org/wiki/Fedora_11_Mass_Rebuild

* Sun Dec 28 2008 Adam Goode <adam@spicenitz.org> - 7.16.4-1
- New release

* Sun Dec 21 2008 Adam Goode <adam@spicenitz.org> - 7.16.3-1
- New release
- Update description

* Sat Nov 29 2008 Ignacio Vazquez-Abrams <ivazqueznet+rpm@gmail.com> - 7.14.5-2
- Rebuild for Python 2.6

* Sat Aug 30 2008 Adam Goode <adam@spicenitz.org> - 7.14.5-1
- New release

* Fri Jun 20 2008 Adam Goode <adam@spicenitz.org> - 7.14.4-1
- New release

* Sat Mar 15 2008 Adam Goode <adam@spicenitz.org> - 7.14.1-1
- New release

* Mon Mar 10 2008 Adam Goode <adam@spicenitz.org> - 7.14.0-1
- New release
- Remove GCC 4.3 patch (upstream)

* Sat Feb  9 2008 Adam Goode <adam@spicenitz.org> - 7.12.5-5
- Fix GCC 4.3 build

* Sat Feb  9 2008 Adam Goode <adam@spicenitz.org> - 7.12.5-4
- GCC 4.3 mass rebuild

* Tue Oct 23 2007 Adam Goode <adam@spicenitz.org> - 7.12.5-3
- Eliminate build differences in version.h to work on multiarch

* Mon Oct 15 2007 Adam Goode <adam@spicenitz.org> - 7.12.5-2
- Rebuild for OpenEXR update

* Fri Sep 21 2007 Adam Goode <adam@spicenitz.org> - 7.12.5-1
- New upstream release

* Thu Aug 16 2007 Adam Goode <adam@spicenitz.org> - 7.12.4-2
- Add Conflicts for doc
- Update doc package description

* Thu Aug 16 2007 Adam Goode <adam@spicenitz.org> - 7.12.4-1
- New upstream release
- Update License tag

* Tue Jul 24 2007 Adam Goode <adam@spicenitz.org> - 7.12.2-1
- New stable release 7.12

* Sat May  5 2007 Adam Goode <adam@spicenitz.org> - 7.12.0-1
- New upstream release

* Thu Aug 31 2006 Adam Goode <adam@spicenitz.org> - 7.10.21-1
- New upstream release

* Fri Jul 28 2006 Adam Goode <adam@spicenitz.org> - 7.10.20-3
- Include results of running automake in the patch for undefined symbols
- No longer run automake or autoconf (autoconf was never actually necessary)

* Mon Jul 24 2006 Adam Goode <adam@spicenitz.org> - 7.10.20-2
- Eliminate undefined non-weak symbols in libvipsCC.so

* Fri Jul 21 2006 Adam Goode <adam@spicenitz.org> - 7.10.20-1
- New upstream release
- Updated for FC5

* Tue Dec 14 2004 John Cupitt <john.cupitt@ng-london.org.uk> 7.10.8
- updated for 7.10.8
- now updated from configure
- implicit deps and files

* Wed Jul 16 2003 John Cupitt <john.cupitt@ng-london.org.uk> 7.8.10
- updated for 7.8.10
- updated %%files
- copies formatted docs to install area

* Wed Mar 12 2003 John Cupitt <john.cupitt@ng-london.org.uk> 7.8.8
- updated for 7.8.8, adding libdrfftw

* Mon Feb  3 2003 John Cupitt <john.cupitt@ng-london.org.uk> 7.8.7-2
- hack to change default install prefix to /usr/local

* Thu Jan 30 2003 John Cupitt <john.cupitt@ng-london.org.uk> 7.8.7-1
- first stab at an rpm package for vips
