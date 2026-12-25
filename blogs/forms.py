from django import forms

from .models import BlogPost


class NewPostForm(forms.ModelForm):
    def clean_text(self):
        # 多行表单在浏览器提交时通常会转成 CRLF，统一为 LF 再保存。
        return self.cleaned_data["text"].replace("\r\n", "\n").replace("\r", "\n")

    class Meta:
        model = BlogPost
        fields = ("title", "text")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "给文章起个标题"}),
            "text": forms.Textarea(attrs={"rows": 10, "placeholder": "从第一句话开始……"}),
        }


class EditPostForm(NewPostForm):
    """复用输入规则，编辑时必须显式指定已有的记录。"""

    def __init__(self, *args, instance, **kwargs):
        if instance is None or instance.pk is None:
            raise ValueError("编辑表单需要一篇已保存的文章。")
        super().__init__(*args, instance=instance, **kwargs)
