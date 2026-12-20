from django import forms

from .models import ProjectComment, ProjectRequest, ProjectUpdate


class ProjectRequestForm(forms.ModelForm):
    class Meta:
        model = ProjectRequest
        fields = [
            'title',
            'customer_name',
            'email',
            'phone',
            'organization',
            'project_type',
            'description',
            'required_features',
            'budget_estimate',
            'preferred_timeline',
            'reference_attachment',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'A short name for your project'}),
            'customer_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+254 ...'}),
            'organization': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Company or organization'}),
            'project_type': forms.Select(attrs={'class': 'form-select'}, choices=[
                ('', 'Select a project type'),
                ('Corporate website', 'Corporate website'),
                ('Custom web application', 'Custom web application'),
                ('E-commerce website', 'E-commerce website'),
                ('School or student system', 'School or student system'),
                ('Landing page', 'Landing page'),
                ('Maintenance or support', 'Maintenance or support'),
                ('Other', 'Other'),
            ]),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Describe the problem, users and expected outcome.'}),
            'required_features': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'List important features or integrations.'}),
            'budget_estimate': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Example: KES 150,000'}),
            'preferred_timeline': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Example: 6-8 weeks'}),
            'reference_attachment': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }


class ProjectCommentForm(forms.ModelForm):
    class Meta:
        model = ProjectComment
        fields = ('update', 'message')
        widgets = {
            'update': forms.Select(attrs={'class': 'form-select'}),
            'message': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Ask a question or share information about your project.',
            }),
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.project = project
        self.fields['update'].required = False
        self.fields['update'].empty_label = 'General project comment'
        self.fields['update'].queryset = (
            ProjectUpdate.objects.filter(project=project) if project else ProjectUpdate.objects.none()
        )

    def clean_update(self):
        update = self.cleaned_data.get('update')
        if update and (self.project is None or update.project_id != self.project.pk):
            raise forms.ValidationError('Choose an update from this project.')
        return update


class StaffProjectProgressForm(forms.ModelForm):
    update_message = forms.CharField(
        label='New client update',
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Share a progress update with the client.',
        }),
    )
    image = forms.ImageField(
        label='Screenshot',
        required=False,
        validators=ProjectUpdate._meta.get_field('image').validators,
        widget=forms.ClearableFileInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = ProjectRequest
        fields = (
            'status',
            'stage',
            'progress_percent',
            'auto_progress_from_milestones',
            'staging_url',
        )
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'stage': forms.Select(attrs={'class': 'form-select'}),
            'progress_percent': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'max': 100,
            }),
            'staging_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://preview.example.com',
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('image') and not cleaned_data.get('update_message', '').strip():
            self.add_error('update_message', 'Add an update message when attaching a screenshot.')
        return cleaned_data
