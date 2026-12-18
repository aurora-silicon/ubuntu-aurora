# Archive keys

- `aurora-ubuntu-archive.asc` and `../../../keys/fingerprint.txt` carry the official Aurora APT archive signing key (`archive@aurorasilicon.org`, fingerprint `EC1D8379B48ADD58D5C8A74E52BF31CC0019FCFE`), shared across official Aurora APT distributions (`debian-aurora` and `ubuntu-aurora`).
- Its private half lives in the `testing-signing` environment (`UBUNTU_SIGNING_KEY` / `UBUNTU_SIGNING_PASSPHRASE`).
- `development.asc` exists only in a local checkout: `scripts/dev-signing-key` writes it, for images that are built and tested locally and never published. It is ignored by git, and `scripts/sign-repository.py --production` refuses to publish a keyring that contains it.
