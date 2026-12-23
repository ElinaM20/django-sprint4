from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone

from core.constants import FIELDS_MAX_LENGTH, STR_LENGTH
from core.models import PublishedAndCreatedAt

User = get_user_model()


class Category(PublishedAndCreatedAt):
    title = models.CharField('Заголовок', max_length=FIELDS_MAX_LENGTH)
    description = models.TextField('Описание')
    slug = models.SlugField(
        'Идентификатор',
        help_text='Идентификатор страницы для URL; разрешены символы '
                  'латиницы, цифры, дефис и подчёркивание.',
        unique=True
    )

    class Meta(PublishedAndCreatedAt.Meta):
        verbose_name = 'категория'
        verbose_name_plural = 'Категории'

    def __str__(self) -> str:
        return self.title[:STR_LENGTH]


class Location(PublishedAndCreatedAt):
    name = models.CharField('Название места', max_length=FIELDS_MAX_LENGTH)

    class Meta(PublishedAndCreatedAt.Meta):
        verbose_name = 'местоположение'
        verbose_name_plural = 'Местоположения'

    def __str__(self) -> str:
        return self.name[:STR_LENGTH]


class PostQuerySet(models.QuerySet):
    def public(self):
        """Посты, которые уже можно показывать любому посетителю."""
        return self.filter(
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now(),
        )

    def visible_to(self, user):
        """Собственные посты видны автору независимо от статуса публикации."""
        published = self.public()
        if user.is_authenticated:
            return published | self.filter(author=user)
        return published

    def with_details(self):
        return self.select_related(
            'author', 'category', 'location',
        ).annotate(
            comment_count=models.Count('comments'),
        ).order_by('-pub_date', '-pk')


class Post(PublishedAndCreatedAt):
    title = models.CharField('Заголовок', max_length=FIELDS_MAX_LENGTH)
    text = models.TextField('Текст')
    pub_date = models.DateTimeField(
        'Дата и время публикации',
        help_text='Если установить дату и время в будущем — '
                  'можно делать отложенные публикации.'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name='Автор публикации',
    )
    location = models.ForeignKey(
        Location,
        blank=True, null=True,
        on_delete=models.SET_NULL,
        verbose_name='Местоположение'
    )
    category = models.ForeignKey(
        Category, null=True,
        on_delete=models.SET_NULL,
        verbose_name='Категория'
    )

    image = models.ImageField(
        'Изображение', upload_to='post_images/', blank=True,
    )

    objects = PostQuerySet.as_manager()

    class Meta:
        default_related_name = 'posts'
        verbose_name = 'публикация'
        verbose_name_plural = 'Публикации'
        ordering = ('-pub_date', )

    def __str__(self) -> str:
        return self.title[:STR_LENGTH]


class Comment(models.Model):
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name='comments',
        verbose_name='Публикация',
    )
    author = models.ForeignKey(
        User, on_delete=models.CASCADE,
        verbose_name='Автор',
    )
    text = models.TextField('Комментарий')
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'комментарий'
        verbose_name_plural = 'Комментарии'

    def __str__(self):
        return self.text[:50]
