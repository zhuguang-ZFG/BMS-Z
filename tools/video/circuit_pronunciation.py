"""Pronounce schematic designators and netlist nodes without changing caption offsets."""
import re


TOKENS = re.compile(r'(?<![A-Za-z0-9])(?:R[12]|in|out)(?![A-Za-z0-9])')
VERSION = 'circuit-terms-v1'
NODE_SOUNDS = {'in': ('ˈɪ', 'n'), 'out': ('ˈa', 'ʊ', 't')}


def readings(text):
    spoken = list(text)
    sounds = {}
    for match in TOKENS.finditer(text):
        token = match.group()
        if token in NODE_SOUNDS:
            sounds.update((match.start() + i, ipa) for i, ipa in enumerate(NODE_SOUNDS[token]))
        else:
            spoken[match.end() - 1] = {'1': '一', '2': '二'}[token[-1]]
    return ''.join(spoken), sounds
