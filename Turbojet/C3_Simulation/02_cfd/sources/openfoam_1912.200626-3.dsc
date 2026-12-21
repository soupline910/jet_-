-----BEGIN PGP SIGNED MESSAGE-----
Hash: SHA512

Format: 3.0 (quilt)
Source: openfoam
Binary: openfoam, libopenfoam, openfoam-examples
Architecture: any all
Version: 1912.200626-3
Maintainer: Debian Science Maintainers <debian-science-maintainers@lists.alioth.debian.org>
Uploaders: Kurt Kremitzki <kkremitzki@debian.org>
Homepage: https://openfoam.com
Standards-Version: 4.6.2
Vcs-Browser: https://salsa.debian.org/science-team/openfoam
Vcs-Git: https://salsa.debian.org/science-team/openfoam.git
Testsuite: autopkgtest
Build-Depends: architecture-is-64-bit, bison, cmake, debhelper-compat (= 13), flex, gawk, libreadline-dev, mpi-default-bin, mpi-default-dev, libscotch-dev, libboost-system-dev, libfl-dev, libcgal-dev, libfftw3-dev, libptscotch-dev, zlib1g-dev
Package-List:
 libopenfoam deb science optional arch=any
 openfoam deb science optional arch=any
 openfoam-examples deb science optional arch=all
Checksums-Sha1:
 ecbe7753fe485ca650f3487ac1a85872c9a93191 45040979 openfoam_1912.200626.orig.tar.bz2
 f9fc2584175f7b8f6991e6aa4187cf81a9231cd2 6620 openfoam_1912.200626-3.debian.tar.xz
Checksums-Sha256:
 c75ca0f04cc4f49708296c1926cbde9d0138b3fef298fed54270dfe29e2df404 45040979 openfoam_1912.200626.orig.tar.bz2
 f2a9218de53cde79efa2e274e00323419f705e931fd85146d1ea5ce13e9c6ab5 6620 openfoam_1912.200626-3.debian.tar.xz
Files:
 ad37e0036145b183919a50060487e039 45040979 openfoam_1912.200626.orig.tar.bz2
 f6f4704ad87c968906e5986b6a1d6ad1 6620 openfoam_1912.200626-3.debian.tar.xz

-----BEGIN PGP SIGNATURE-----

iQIzBAEBCgAdFiEEck1gkzcRPHEFUNdHPCZ2P2xn5uIFAmbFtkQACgkQPCZ2P2xn
5uJJ+Q/+P773gCXDFvViVp31mGrNRtnN6/KnZ54kTQs13PJORlgpy0NHH1CpIFwX
NgtQFZHGq4orC9H45V8AQo+snLTjOcQNSdKrPxpeg4PMJsMjiHA/PKf1FHtRdJXh
sO1fbw891n3IZhb1MFUj6GqkOLmCtaL13G6TOT6te1EUx7pI5drxOvIKVuIi50jl
DZ9YKghSGPTouerpi9TD2Bf48Uq7K4A+VK1P17je97is0d/ZJaiDjpbU52LJeqDl
3y9HpDBYkPsU6ajOE1NTD1hjS0lBgOGr7T8IxJtXBoLxy74uqQqWP5pPg9H7Nh6t
wAobjM9qgdVK6fqsDex4UuXGzIiH8nyi0V2BnjBzpb17KYe2YG7aQN3pcW1qAkHI
5s/2TWgO/45m67QlILsp20al3lQSTeAMwpAnClr1EHtbsQHs++4jD3Kb55wGuySr
y/dUc32I+dbF9DtAxwDBKTBlMrwZN1QJCFmp4PsGEJRUhNp4jQDYym87mrs4vcTL
wiz2igzs2YrP6wsoypbcS1bH2SiBtZ7NtysJH4k16zUmC7G8l5cJC+zQ+TZyi87b
2+65YvCE6SKw6RUYc/YYahKtJ9Zs/BCxIIhSCMsSDgSsn1RbEMR34e/7/n4TK9dy
jJL9mt4LyPxEVje5TOCHGYDi+3fVgbHlS6eW+Wp6MbBtEv1aw3E=
=ZVK3
-----END PGP SIGNATURE-----
