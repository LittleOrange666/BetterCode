import re
import subprocess
from dataclasses import dataclass
from enum import Enum
from tempfile import mkstemp

import clang.cindex

index = clang.cindex.Index.create()


class TokenType(Enum):
    KEYWORD = 'keyword'
    IDENTIFIER = 'identifier'
    LITERAL = 'literal'
    PUNCTUATION = 'punctuation'


@dataclass
class Token:
    spelling: str
    kind: TokenType


class BlockType(Enum):
    BRACES = '{}'
    SQUARE = '[]'
    PARENTHESES = '()'
    NONE = '  '


@dataclass
class Block:
    content: list[list]
    typ: BlockType

    def __post_init__(self):
        self.content = [o for o in self.content if o]


def main():
    source_file = 'a.cpp'
    tmp_file = mkstemp(suffix='.cpp')[1]
    tmp_file0 = mkstemp(suffix='.cpp')[1]
    with open(source_file) as f:
        lines = f.readlines()
    pattern = re.compile(r'^\s*#include\s*<[^>]*>\s*$')
    with open(tmp_file, 'w', encoding='utf-8') as f0:
        for line in lines:
            if not pattern.match(line):
                f0.write(line)
    subprocess.call(['g++', '-E', tmp_file], stdout=open(tmp_file0, 'w'))
    source_code = open(tmp_file0, 'r').read()
    source_lines = source_code.splitlines()
    source_code = '\n'.join(l for l in source_lines if l and l[0] != "#")
    open(tmp_file0, 'w').write(source_code)
    tu = index.parse(tmp_file0, args=['-std=c++17'])
    tokens0 = [Token(o.spelling, TokenType[o.kind.name]) for o in tu.cursor.get_tokens()]

    # print(*(o.spelling+f"({o.kind.name[0]})" for o in tu.cursor.get_tokens()))
    tokens = []
    for token in tokens0:
        if tokens and tokens[-1].kind == TokenType.KEYWORD and token.kind == TokenType.KEYWORD:
            if tokens[-1].spelling.endswith("long") and token.spelling in ("long", "int", "double", "float"):
                tokens[-1].spelling += ' ' + token.spelling
                continue
            if tokens[-1].spelling in ("unsigned", "signed") and token.spelling in ("int", "long", "short"):
                tokens[-1].spelling += ' ' + token.spelling
                continue
        tokens.append(token)

    # print(*(token.spelling for token in tokens))

    def dfs(i, typ: BlockType):
        dat = [[]]
        while i < len(tokens):
            token: Token = tokens[i]
            i += 1
            if token.kind == TokenType.PUNCTUATION:
                if token.spelling == '{':
                    i, sub_dat = dfs(i, BlockType.BRACES)
                    dat[-1].append(sub_dat)
                elif token.spelling == '}':
                    return i, Block(dat, BlockType.BRACES)
                elif token.spelling == '[':
                    i, sub_dat = dfs(i, BlockType.SQUARE)
                    dat[-1].append(sub_dat)
                elif token.spelling == ']':
                    return i, Block(dat, BlockType.SQUARE)
                elif token.spelling == '(':
                    i, sub_dat = dfs(i, BlockType.PARENTHESES)
                    dat[-1].append(sub_dat)
                elif token.spelling == ')':
                    return i, Block(dat, BlockType.PARENTHESES)
                elif token.spelling == ';':
                    dat.append([])
                else:
                    dat[-1].append(token)
            else:
                dat[-1].append(token)
        if typ != BlockType.NONE:
            raise ValueError(f"Unmatched block type: {typ}")
        return i, Block(dat, typ)

    _, res = dfs(0, BlockType.NONE)

    def print_block(block: Block | Token) -> str:
        if isinstance(block, Token):
            return f"{block.spelling!r}"
        else:
            txt = " ; ".join(" ".join(print_block(o) for o in line) for line in block.content)
            return f"{block.typ.value[0]} {txt} {block.typ.value[1]}"

    # print(res)
    # print(print_block(res))
    scores = {
        "literal": 0,
        "identifier": 0,
        "keyword": 0,
        "punctuation": 0,
    }

    def cal_block(block: Block | Token):
        if isinstance(block, Token):
            scores[block.kind.value] += 1 if block.kind != TokenType.LITERAL else len(block.spelling)
        else:
            if block.typ == BlockType.SQUARE:
                scores["punctuation"] += 1
            for line in block.content:
                for o in line:
                    cal_block(o)

    cal_block(res)
    for key, value in scores.items():
        print(f"{key}: {value}")
    total = scores["literal"] + scores["identifier"] * 4 + scores["keyword"] * 4 + scores["punctuation"] * 4
    print(f"Total score: {total}")


if __name__ == "__main__":
    main()
