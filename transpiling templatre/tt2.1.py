import re

from typing import TypeAlias
from dataclasses import dataclass

TOKEN_REGEX = [
	("NUMBER", r"\d+"),
	("IDENT", r"[a-zA-Z_]+"), # string with underscores
	("DOT", r"\."),
	("LPARA", r"\("),
	("RPARA", r"\)"),
	("LBRACE", r"\{"),
	("RBRACE", r"\}"),
	("OP", r"[<>]"), # look for < or >
	("NEWLINE", r"\n"),
	("SKIP", r"[ \t]+"), # whitespace
]

Token: TypeAlias = tuple[str, str]

def tokenize(code: str) -> list[Token]:
	tokens = []
	i = 0

	while i < len(code):
		for name, pattern in TOKEN_REGEX:
			match = re.match(pattern, code[i:])
			if match:
				text = match.group(0)
				if name != "SKIP":
					tokens.append((name, text))
				i += len(text)
				break
		else:
			raise SyntaxError(f"Unexpected character: {code[i]}")

	return tokens

@dataclass
class Statement:
	pass


@dataclass
class Move(Statement):
	direction: str


@dataclass
class Repeat(Statement):
	count: int
	body: list[Statement]


@dataclass
class If(Statement):
	left: str
	oper: str
	right: str
	body: list[Statement]


class Parser:
	def __init__(self, tokens: list[Token]):
		self.tokens = tokens
		self.pos = 0

	def peek(self) -> Token | None:
		return self.tokens[self.pos] if self.pos < len(self.tokens) else None

	def consume(self) -> Token:
		tok = self.peek()
		self.pos += 1
		return tok

	def parse(self) -> list[Statement]:
		program = []
		while self.peek():
			stmt = self.parse_statement()
			if stmt:
				program.append(stmt)
		return program

	def parse_statement(self) -> Statement | None:
		tok = self.peek()
		if not tok:
			return

		match tok[1]:
			case "Move":
				self.consume()
				self.consume() # (
				direction = self.consume()[1]
				self.consume() # )
				return Move(direction)

			case "repeat":
				self.consume()
				count = int(self.consume()[1])
				self.consume()  # {
				body = self.parse_block()
				return Repeat(count, body)

			case "if":
				self.consume()
				
				left = self.consume()[1]
				oper = self.consume()[1]
				right = self.consume()[1]
				self.consume()  # {
				
				body = self.parse_block()
				return If(left, oper, right, body)

		self.consume()  # skip unknown

	def parse_block(self) -> list[Statement]:
		statements = []
		while self.peek() and self.peek()[0] != "RBRACE":
			stmt = self.parse_statement()
			if stmt:
				statements.append(stmt)
		self.consume()  # }
		return statements


def generate_c(node: Statement) -> str:
	match node:
		case Move():
			return f"move({node.direction});"
		
		case Repeat():
			body = "\n".join(generate_c(n) for n in node.body)
			return f"for (int i = 0; i < {node.count}; i++) {{\n{body}\n}}"

		case If():
			body = "\n".join(generate_c(n) for n in node.body)
			return f"if ({node.left} {node.oper} {node.right}) {{\n{body}\n}}"

	raise ValueError("unimplemented statement in generator")

code = """
action MoveCorrected
{
	Move(FORWARD)
}
"""
# stanza Debug
# {
# 	Move(forward(0.5)).until(sees_tape)
# 	Turn(left).for_time(1000)

# 	MoveCorrected(forward).until(sees_tape)
# }
# """

tokens = tokenize(code)
parser = Parser(tokens)
ast = parser.parse()
print(ast)
output = "\n".join(generate_c(node) for node in ast)

print(tokens)
print(output)