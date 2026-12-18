# Build from the local checkout with makepkg -si.
pkgname=hexora.ultimate
pkgver=1.1.0
pkgrel=1
pkgdesc="Interactive shell for randomizing filenames with hexadecimal identifiers"
arch=('any')
url="https://github.com/Fillos-A98/HashRandomSetter"
depends=('python>=3.11' 'python-rich>=13' 'python-prompt_toolkit>=3.0.38')
makedepends=('python-build' 'python-installer' 'python-setuptools>=68' 'python-wheel')

prepare() {
    mkdir -p "$srcdir/$pkgname"/{hexora_ultimate,tests}
    cp "$startdir"/{README.md,pyproject.toml} "$srcdir/$pkgname/"
    cp "$startdir"/hexora_ultimate/*.py "$srcdir/$pkgname/hexora_ultimate/"
    cp "$startdir"/tests/*.py "$srcdir/$pkgname/tests/"
}

build() {
    cd "$srcdir/$pkgname"
    python -m build --wheel --no-isolation
}

check() {
    cd "$srcdir/$pkgname"
    python -m unittest discover -s tests -v
}

package() {
    cd "$srcdir/$pkgname"
    python -m installer --destdir="$pkgdir" dist/*.whl
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
}
