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
    FOR = '()for'
    WHILE = '()while'
    IF = '()if'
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
        par = BlockType.PARENTHESES
        while i < len(tokens):
            token: Token = tokens[i]
            i += 1
            if token.kind == TokenType.PUNCTUATION:
                if token.spelling == '{':
                    i, sub_dat = dfs(i, BlockType.BRACES)
                    dat[-1].append(sub_dat)
                elif token.spelling == '}':
                    return i, Block(dat, typ)
                elif token.spelling == '[':
                    i, sub_dat = dfs(i, BlockType.SQUARE)
                    dat[-1].append(sub_dat)
                elif token.spelling == ']':
                    return i, Block(dat, typ)
                elif token.spelling == '(':
                    i, sub_dat = dfs(i, par)
                    dat[-1].append(sub_dat)
                elif token.spelling == ')':
                    return i, Block(dat, typ)
                elif token.spelling == ';':
                    dat.append([])
                else:
                    dat[-1].append(token)
            else:
                dat[-1].append(token)
            par = BlockType.PARENTHESES
            if token.kind == TokenType.KEYWORD:
                if token.spelling == "for":
                    par = BlockType.FOR
                elif token.spelling == "while":
                    par = BlockType.WHILE
                elif token.spelling == "if":
                    par = BlockType.IF
        if typ != BlockType.NONE:
            raise ValueError(f"Unmatched block type: {typ}")
        return i, Block(dat, typ)

    _, res = dfs(0, BlockType.NONE)

    def print_block(block: Block | Token | list) -> str:
        if isinstance(block, list):
            return " | ".join(print_block(o) for o in block)
        elif isinstance(block, Token):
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
        "declaration": 0
    }

    def cal_block(block: Block | Token):
        if isinstance(block, Token):
            scores[block.kind.value] += 1 if block.kind != TokenType.LITERAL else len(block.spelling)
        else:
            if block.typ == BlockType.SQUARE:
                scores["punctuation"] += 1
            for i, line in enumerate(block.content):
                can_declare = block.typ in (BlockType.BRACES, BlockType.NONE) or block.typ == BlockType.FOR and i == 0
                if can_declare:
                    def okf(idx, ts):
                        return idx < len(line) and isinstance(line[idx], Token) and line[idx].kind in ts

                    if okf(0, (TokenType.KEYWORD, TokenType.IDENTIFIER)):
                        r = 0
                        ok = True
                        if 1 < len(line) and isinstance(line[1], Token) and line[1].spelling == '<':
                            ok = False
                            while not ok and r+1 < len(line):
                                r += 1
                                cc = 0
                                for i in range(0, r+1):
                                    if isinstance(line[i], Token) and line[i].spelling == '<':
                                        cc += 1
                                    elif isinstance(line[i], Token) and line[i].spelling == '>':
                                        cc -= 1
                                        if cc == 0:
                                            ok = True
                                            break
                                    elif not okf(i, (TokenType.KEYWORD, TokenType.IDENTIFIER)):
                                        break
                        if okf(r+1, (TokenType.IDENTIFIER,)) and ok:
                            sp = r+1
                            ed = sp
                            ps = [sp]
                            while Token(",", TokenType.PUNCTUATION) in line[ed+1:]:
                                p = line.index(Token(",", TokenType.PUNCTUATION), ed+1)
                                if okf(p+1, (TokenType.IDENTIFIER,)):
                                    ps.append(p+1)
                                    ed = p + 1
                            for j in ps:
                                # print(f"Declaration: {print_block(line[:sp]+[line[j]])}")
                                scores["declaration"] += 1

                for o in line:
                    cal_block(o)

    cal_block(res)
    for key, value in scores.items():
        print(f"{key}: {value}")
    total = (scores["literal"] + scores["identifier"] * 4 + scores["keyword"] * 4 + scores["punctuation"] * 4 +
             scores["declaration"] * 8)
    print(f"Total score: {total}")


if __name__ == "__main__":
    main()
