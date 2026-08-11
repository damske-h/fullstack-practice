from django.shortcuts import render, get_object_or_404
# from django.http import HttpResponse
# from django.template import loader
# from django.http import Http404

from .models import Task

# Create your views here.
def index(request):
    latest_task_list = Task.objects.order_by('-created_at')[:5]
    context = {'latest_task_list': latest_task_list}

    # Version without render shortcut
    # template = loader.get_template('tasks/index.html')
    # return HttpResponse(template.render(context, request))

    return render(request, 'tasks/index.html', context)

def detail(request, task_id):

    # Version without render shortcut
    # try:
    #     task = Task.objects.get(pk=task_id)
    # except Task.DoesNotExist:
    #     raise Http404("Task does not exist")

    task = get_object_or_404(Task, pk=task_id)
    context = {'task': task}
    return render(request, 'tasks/detail.html', context)