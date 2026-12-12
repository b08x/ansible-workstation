%global goipath         github.com/wagoodman/dive
Version:                0.13.1

%gometa -L -f

%bcond_without check

Name:           dive
Release:        1%{?dist}
Summary:        A tool for exploring layers in a docker image

License:        MIT
URL:            https://github.com/wagoodman/dive
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz

BuildRequires:  golang

%description
%{summary}. dive lets you navigate through the contents of each layer of a
Docker/OCI image without extracting the whole archive: it shows the file
tree per layer, highlights what changed between layers (added, modified,
removed files), and estimates the image efficiency ("potential wasted space").

%prep
%goprep -p1
# No vendor blob is shipped: vendor the module closure from the upstream
# go.mod/go.sum at prep time so the build is self-sufficient from Source0 only.
go mod vendor

%build
%global gomodulesmode GO111MODULE=on
# Version stamping per upstream .goreleaser.yaml (main.version in main.go);
# the vendored module closure makes `go build` default to -mod=vendor.
export GO_LDFLAGS="-X main.version=%{version}"
%gobuild -o %{gobuilddir}/bin/%{name} %{goipath}

%install
install -m 0755 -vd                     %{buildroot}%{_bindir}
install -m 0755 -vp %{gobuilddir}/bin/* %{buildroot}%{_bindir}/

%if %{with check}
%check
%gocheck2
%endif

%files
%license LICENSE
%doc README.md
%{_bindir}/%{name}

%changelog
* Sat Dec 12 2026 Robert Pannick <rwpannick@gmail.com> - 0.13.1-1
- Initial package
