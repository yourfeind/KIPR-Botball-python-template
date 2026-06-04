import os, sys
sys.path.append("/usr/lib")
import _kipr as k

import time
from dataclasses import dataclass
from typing import Callable, TypeAlias
from enum import IntEnum, auto, global_enum
from pathlib import Path

@dataclass
class Component:
	port: int


@dataclass
class Motor(Component):
	speed: int

	def set_direction(self, dir: int):
		k.move_at_velocity(self.port, self.speed * dir)


@dataclass
class Servo(Component):
	def set_position(self, position: int):
		k.set_servo_position(self.port, position)


@dataclass
class Sensor(Component):
	threshold: int

	def is_above_threshold(self) -> bool:
		return k.analog(self.port) > self.threshold

@global_enum
class Axis(IntEnum):
	FORWARD = auto()
	BACKWARD = auto()
	LEFT = auto()
	RIGHT = auto()


# ONLY NEEDED FOR PYLANCE
if TYPE_CHECKING:
	FORWARD = 1
	BACKWARD = 1
	LEFT = 2
	RIGHT = 3

# conditions

Condition: TypeAlias = Callable[[], bool] # kinda like our previous C condition

def for_time(duration: int) -> Condition:
	end_time = time.perf_counter() + duration / 1000

	return lambda: time.perf_counter() > end_time



def main(wheelconfig):
	# current and recursive discovery
	txt_files = list(Path('.').rglob('*.bbs')) # prob can only py or c and h

	if len(txt_files) == 0:
		#oops prob cant have custom extensions :skul:
		raise FileNotFoundError("No files discovered")

	# this will be transpiled anyway soo.... !!!! (if it even works)
	with open(txt_files[0]) as file:
		for line in file:


def transpile_line(line: str):
	


main()