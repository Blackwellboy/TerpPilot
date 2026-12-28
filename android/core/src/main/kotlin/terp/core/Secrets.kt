package terp.core

// A password row is never read. Also keep requests that name a secret out of the records.
private val secret = Regex(
    """(?i)\b(?:pass[\s_-]?(?:words?|phrase|code|key)|pwd|pin|otp|(?:one[\s-]?time|sign[\s-]?in|verification|security|recovery|backup) codes?|""" +
        """api[\s_-]?key|access[\s_-]?token|bearer|contraseña|senha|passwort|mot de passe|parola|пароль|hasło)\b|""" +
        """密码|密碼|パスワード|비밀번호|كلمة المرور|पासवर्ड|sk-[a-zA-Z0-9_-]{16,}|https?://[^\s/?#]*@|""" +
        """[?&#](?:key|token|api_key|password|secret|access_token)="""
)

fun containsSecret(text: String) = secret.containsMatchIn(text)
