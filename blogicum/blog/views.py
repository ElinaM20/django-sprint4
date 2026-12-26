from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import CreateView

from .forms import AccountForm, PublicationForm, ResponseForm
from .models import Category, Comment, Post


def get_posts(posts, only_published=True):
    """Фильтрует публикации и добавляет количество комментариев."""
    if only_published:
        posts = posts.filter(
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now(),
        )
    return posts.select_related(
        'author', 'category', 'location',
    ).annotate(
        comment_count=Count('comments'),
    ).order_by(*Post._meta.ordering)


def paginate_posts(request, posts):
    """Возвращает одну страницу списка публикаций."""
    paginator = Paginator(posts, 10)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    posts = get_posts(Post.objects.all())
    return render(request, 'blog/index.html', {
        'page_obj': paginate_posts(request, posts),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True,
    )
    posts = get_posts(category.posts.all())
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': paginate_posts(request, posts),
    })


def profile(request, username):
    user = get_object_or_404(get_user_model(), username=username)
    posts = get_posts(user.posts.all(), only_published=request.user != user)
    return render(request, 'blog/profile.html', {
        'profile': user,
        'page_obj': paginate_posts(request, posts),
    })


class RegistrationPage(CreateView):
    template_name = 'registration/registration_form.html'
    form_class = UserCreationForm
    success_url = reverse_lazy('login')


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def edit_profile(request):
    form = AccountForm(request.POST or None, instance=request.user)
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


def post_detail(request, post_id):
    post = get_object_or_404(Post.objects.all(), pk=post_id)
    if request.user != post.author:
        post = get_object_or_404(
            get_posts(Post.objects.all()), pk=post_id,
        )
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': ResponseForm(),
        'comments': post.comments.select_related('author'),
    })


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def create_post(request):
    form = PublicationForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = PublicationForm(
        request.POST or None, request.FILES or None, instance=post,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PublicationForm(instance=post),
    })


def get_visible_post(user, post_id):
    """Возвращает доступный пользователю пост или ошибку 404."""
    post = get_object_or_404(Post, pk=post_id)
    if user != post.author:
        post = get_object_or_404(
            get_posts(Post.objects.all()), pk=post_id,
        )
    return post


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_visible_post(request.user, post_id)
    form = ResponseForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def edit_comment(request, post_id, comment_id):
    post = get_visible_post(request.user, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = ResponseForm(request.POST or None, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment, 'form': form,
    })


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def delete_comment(request, post_id, comment_id):
    post = get_visible_post(request.user, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
