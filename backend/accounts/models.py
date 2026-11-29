from django.contrib.auth.models import AbstractUser, UserManager
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower


# Имя пользователя как в Instagram: латинские буквы, цифры, точка и _, до 30 символов.
# Точка — не в начале, не в конце и не две подряд. Хотя бы одна буква
# (одни цифры при входе означают номер телефона).
# Заглавные буквы можно вводить — они сохраняются маленькими (User.normalize_username).
USERNAME_MAX_LENGTH = 30
username_validator = RegexValidator(
    regex=r'^(?=.*[A-Za-z])(?!\.)(?!.*\.\.)(?!.*\.$)[A-Za-z0-9._]+$',
    message=(
        'Только латинские буквы, цифры, точка и _. Хотя бы одна буква. '
        'Точка не в начале, не в конце и не две подряд.'
    ),
)


class AccountManager(UserManager):
    # Вход и админка: 'User', 'USER' и 'user' — один пользователь
    def get_by_natural_key(self, username):
        return self.get(**{self.model.USERNAME_FIELD: self.model.normalize_username(username)})


# Таджикистан: +992 и ровно 9 цифр (например, +992900123456)
phone_validator = RegexValidator(
    regex=r'^\+992\d{9}$',
    message='Номер телефона: +992 и 9 цифр.'
)


class User(AbstractUser):
    username = models.CharField(
        'имя пользователя',
        max_length=USERNAME_MAX_LENGTH,
        unique=True,
        validators=[username_validator],
        help_text='Латинские буквы, цифры, точка и _. Сохраняется маленькими буквами.',
        error_messages={'unique': 'Это имя пользователя уже занято.'},
    )
    phone_number = models.CharField(
        max_length=13,
        unique=True,
        validators=[phone_validator],
        error_messages={'unique': 'Этот номер телефона уже зарегистрирован.'},
    )
    # Когда пользователь последний раз был в сети (закрыл последнее WebSocket-подключение)
    last_seen = models.DateTimeField(null=True, blank=True)

    # createsuperuser спросит и телефон (без него создавался бы пустой — и второй админ не создастся)
    REQUIRED_FIELDS = ['phone_number']

    objects = AccountManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            # В базе — только маленькие буквы. Вместе с unique это значит,
            # что 'User' и 'user' не могут быть двумя разными пользователями.
            models.CheckConstraint(
                condition=models.Q(username=Lower('username')),
                name='username_is_lowercase',
                violation_error_message='Имя пользователя должно быть маленькими буквами.',
            ),
        ]

    @classmethod
    def normalize_username(cls, username):
        # Используется в create_user, createsuperuser, админке и при входе
        return super().normalize_username(username).strip().lower()

    def save(self, *args, **kwargs):
        if self.username:
            self.username = self.normalize_username(self.username)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username


class PasswordResetCode(models.Model):
    """
    Код из SMS для восстановления пароля (accounts/password_reset.py).
    В базе — только хеш кода, сам код знает лишь владелец телефона.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_codes')
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=['user', '-created_at'], name='reset_code_user_created_idx'),
        ]

    def __str__(self):
        return f'Код для {self.user.username} от {self.created_at:%d.%m %H:%M}'
