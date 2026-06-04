import os, sys
sys.path.append("/usr/lib")
import _kipr as k

import time
from dataclasses import dataclass
from typing import Callable, TypeAlias
from enum import IntEnum, auto, global_enum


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


# move



def move(coord, until):
	parse = coord 
	match


#dir
@dataclass
class Direction:


	def __call__(self, speed):
		return speed

forward = Direction(FORWARD)


@dataclass
class Coordinate:
	speed: int
	units: list[int]


# more ocnditions

left_tape = Sensor(0, 1000)
right_tape = Sensor(1, 1000)
light = Sensor(2, 1000)


sees_left_tape = 	lambda: left_tape.is_above_threshold()
sees_right_tape = 	lambda: right_tape.is_above_threshold()
sees_tape = 		lambda: sees_left_tape() or sees_right_tape()
sees_both_tape = 	lambda: sees_left_tape() and sees_right_tape()

sees_light = lambda: light.is_above_threshold()


def coordinate(config, direction, speed = 1):
	pass

class Action:
	def __call__(speed):
		pass

forward = Action()
	


def main(wheelconfig):
	move(how, until) # basic 
	move(forward(0.5), for_time(1000)) # is this even feasible (onion)
	move(forward, for_time(1000)) #simpllfified

	move_corrected()


main()