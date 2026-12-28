"""DPAPI on Windows; explicitly selected OS keychain elsewhere. No plaintext fallback."""
import sys
import uuid

SERVICE = 'Side-eye'
PREFIX = 'keyring:v1:'


def native_keyring():
    try:
        if sys.platform == 'darwin':
            from keyring.backends.macOS import Keyring
        elif sys.platform.startswith('linux'):
            from keyring.backends.SecretService import Keyring
        else:
            raise ValueError('No supported native credential store on this OS.')
        return Keyring()
    except ImportError as error:
        raise ValueError('Install the native keyring dependencies to save an API key.') from error


def protect(text, decrypt=False):
    if not text:
        return ''
    if sys.platform == 'win32':
        if text.startswith(PREFIX) and decrypt:
            raise ValueError('This credential belongs to another OS. Enter its API key again.')
        from .windows_credentials import protect as dpapi
        return dpapi(text, decrypt)
    keyring = native_keyring()
    try:
        if decrypt:
            if not text.startswith(PREFIX):
                raise ValueError('This key was saved on another OS. Remove it and enter the API key again.')
            value = keyring.get_password(SERVICE, text[len(PREFIX):])
            if value is None:
                raise ValueError('Saved API key is missing from this account’s keychain. Enter it again.')
            return value
        reference = uuid.uuid4().hex
        keyring.set_password(SERVICE, reference, text)
        return PREFIX + reference
    except ValueError:
        raise
    except Exception as error:
        raise ValueError('Native keychain is unavailable or locked. Unlock it before saving an API key. No plaintext copy was saved.') from error


def forget(reference):
    if not reference.startswith(PREFIX):
        return
    from keyring.errors import PasswordDeleteError
    try:
        native_keyring().delete_password(SERVICE, reference[len(PREFIX):])
    except PasswordDeleteError:
        pass
