"""Non-secret model preferences, shared between desktop launches."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

MODELS = {
    'openai': {'gpt-6.3-astra':'GPT-6.3 Astra', 'gpt-6.2-sol':'GPT-6.2 Sol',
               'gpt-5.5':'GPT-5.5', 'gpt-5.4':'GPT-5.4', 'gpt-5.4-mini':'GPT-5.4 mini',
               'gpt-4.1':'GPT-4.1', 'gpt-4.1-mini':'GPT-4.1 mini'},
    'claude': {'claude-opus-4-6':'Opus 4.6', 'claude-sonnet-4-6':'Sonnet 4.6', 'claude-haiku-4-5':'Haiku 4.5'}
}
FILE = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'StataPilot' / 'assistant.json'


def read():
    result = dict(provider='openai', openai='gpt-4.1-mini', claude='claude-haiku-4-5')
    try:
        data = json.loads(FILE.read_text(encoding='utf-8'))
        if data.get('provider') in MODELS:
            result['provider'] = data['provider']
        for key, options in MODELS.items():
            if data.get(key) in options:
                result[key] = data[key]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return result


def check(provider, model):
    if model not in MODELS.get(provider, {}):
        raise ValueError('서비스에 맞는 모델을 선택하세요.')
    return model


def save(provider, model):
    data = read()
    data[provider] = check(provider, model)
    data['provider'] = provider
    FILE.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=FILE.parent, delete=False, mode='w') as f:
        json.dump(data, f)
    os.replace(f.name, FILE)
