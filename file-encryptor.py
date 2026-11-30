
import os
import tempfile
import stat
from pathlib import Path

import keyring
from cryptography.fernet import Fernet


# Fernet is only suitable for small to medium-sized files.
# Stores encryption key in the OS credential storage...
# Replaces the original file with the encrypted one.
# ================= CONFIGURATION =================

ENCRYPT = False  # True = Encrypt, False = Decrypt

FILE_PATH = Path("./encrypted-file.txt")

KEY_SERVICE = "PythonFileEncryption"
KEY_USERNAME = "encryption-key"

# ==================================================

def get_key(encrypt: bool) -> bytes:
    """Retrieve or generate an encryption key using OS credential storage."""

    key = keyring.get_password(KEY_SERVICE, KEY_USERNAME)

    if key is None:
        if not encrypt:
            raise RuntimeError("Encryption key not found!")

        key = Fernet.generate_key().decode()
        keyring.set_password(KEY_SERVICE, KEY_USERNAME, key)

        print("New encryption key securely stored.")

    return key.encode()


def process_file(file_path: Path, encrypt: bool):
    """Encrypt or decrypt a file in place."""

    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    key = get_key(encrypt)
    cipher = Fernet(key)


    original_data = file_path.read_bytes()

    # Process data entirely in memory
    if encrypt:
        processed_data = cipher.encrypt(original_data)
    else:
        processed_data = cipher.decrypt(original_data)

    # Create temporary file in the same directory
    file_permissions = stat.S_IMODE(file_path.stat().st_mode)

    temp_fd, temp_path = tempfile.mkstemp(
        dir=file_path.parent,
        prefix=".encryption_temp_"
    )

    try:
        with os.fdopen(temp_fd, "wb") as temp_file:
            if os.name != "nt":
                os.fchmod(temp_file.fileno(), file_permissions)

            temp_file.write(processed_data)
            temp_file.flush()
            os.fsync(temp_file.fileno())

        # Replace original file only after successful processing
        os.replace(temp_path, file_path)

        print(
            f"File {'encrypted' if encrypt else 'decrypted'} successfully."
        )

    except Exception:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise


if __name__ == "__main__":
    try:
        process_file(FILE_PATH, ENCRYPT)
    except Exception as error:
        print(f"Operation failed: {error}")
