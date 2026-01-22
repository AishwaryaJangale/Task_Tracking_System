import smtplib
from django.core.mail.backends.smtp import EmailBackend

class NoVerifyEmailBackend(EmailBackend):
    """
    SMTP backend that disables SSL verification (for Windows + Python 3.13 issue)
    """
    def _get_socket(self, host, port, timeout):
        import ssl
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE  # disable certificate verification
        if self.use_tls:
            return context.wrap_socket(smtplib.SMTP(host, port, timeout=timeout).sock, server_hostname=host)
        return smtplib.SMTP(host, port, timeout=timeout)
