#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

import copy
import time
from dataclasses import dataclass
from enum import IntEnum, auto, global_enum
from abc import ABC, abstractmethod
from typing import Callable, Any

# ONLY NEEDED FOR PYLANCE
from typing import Self, TYPE_CHECKING


# Basic component classes


@dataclass
class Component:
	port: int


@dataclass
class Motor(Component):
	speed: int

	def set_velocity(self, dir: int):
		k.move_at_velocity(self.port, self.speed * dir) #this could possibly be Super Laggy


@dataclass
class Servo(Component):
	def set_position(self, position: int):
		k.set_servo_position(self.port, position)


@dataclass
class Sensor(Component):
	threshold: int

	def is_above_threshold(self) -> bool:
		return k.analog(self.port) > self.threshold


# Global keywords so no Direction.FORWARD nonsense
@global_enum
class Direction(IntEnum):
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


@dataclass
class Coordinate:
	key: int
	key_reverse: int | None
	units: list[int]

	def expand(self) -> list[Self]:
		if self.key_reverse is None:
			return [self]
		else:
			return [
				type(self)(self.key, None, self.units),
				type(self)(self.key_reverse, None, [x * -1 for x in self.units])
			]		


class WheelConfig:
	def __init__(self, wheels: int, **coords: list[Coordinate]):
		self.wheels = wheels
		self.coords = coords

	def extend(self, **coords: list[Coordinate]) -> Self:
		self_copy = copy.deepcopy(self)
		self_copy.coords = self_copy.coords | coords
		return self_copy

	def register_motors(self, *motors: Motor):
		assert len(motors) == self.wheels
		Action.motors = list(motors)

		for action_name, coordinates in self.coords.items():

			for coordinate in coordinates:
				Action.coordinates[action_name] = coordinate.expand()


class Dispatcher:
	stanzas: list[Callable[[], None]] = []
	queue: list[Callable[[], None]] = []

	def discover_stanzas(self):
		for name, method in globals().items():
			if name.startswith("stanza_"):
				self.stanzas.append(method)
		Logger.process(self, f"discovered {len(self.stanzas)} stanzas in total")

	def _matches(self, stanza, variant) -> bool:
		return not set([
			stanza, stanza.__name__
		]).isdisjoint([
			variant
		])
	
	def queue_add(self, stanza):
		self.queue += stanza

	def queue_all(self) -> Self:
		self.queue.extend(self.stanzas)
		Logger.process(self, f"added {len(self.stanzas)} stanzas to queue")
		return self
	
	def ending_on(self, anchor_stanza):
		for stanza in self.stanzas:
			if self._matches(anchor_stanza, stanza):
				self.queue.remove(stanza)

	def starting_from(self, anchor_stanza):
		for stanza in self.stanzas:
			if not self._matches(anchor_stanza, stanza):
				self.queue.remove(stanza)
	
	def except_stanza(self, *exceptions) -> Self:
		for exception in list(exceptions):
			self.queue.remove(exception)
		return self
	
	def dispatch(self):
		get_time = lambda: time.perf_counter()

		d_start_time = get_time()
		for index, stanza in enumerate(self.queue):
			Logger.process(self, f"running stanza {index}, \"{stanza.__name__}\" ")
			
			s_start_time = get_time()
			stanza()
			s_end_time = get_time()

			Logger.process(self, f"finished stanza {index}, \"{stanza.__name__}\" "
				  f"in {s_end_time - s_start_time:0.2f} seconds")
		d_end_time = get_time()

		Logger.process(self, f"dispatcher finished all {len(self.queue)} stanzas "
			  f"in {d_end_time - d_start_time:0.2f} seconds")


class Action:
	motors: list[Motor]
	coordinates: dict[str, list[Coordinate]] = {}

	def __init__(self, name: str):
		self.name = name

	def __call__(self, dir: int, condition: Callable):
		coord = self.coordinates[self.name][dir]
		for index, motor in enumerate(self.motors):
			motor.set_velocity(coord.units[index])


DOUBLE_WHEEL_CONFIG = WheelConfig(2,
	move=[
		Coordinate(
			FORWARD, BACKWARD,
			[1, 1]
		)
	],
	rotate=[
		Coordinate(
			RIGHT, LEFT,
			[1, -1]
		)
	]
)

QUADRUPLE_WHEEL_CONFIG = WheelConfig(4,
	move=[
		Coordinate(
			FORWARD, BACKWARD,
			[1, 1,
			1, 1,]
		)
	],
	rotate=[
		Coordinate(
			RIGHT, LEFT,
			[1, -1,
			1, -1]
		)
	]
)

MECANUM_WHEEL_CONFIG = QUADRUPLE_WHEEL_CONFIG.extend(
	move=[
		Coordinate(
			RIGHT, LEFT,
			[1, -1,
			-1, 1]
		)
	]
)

# Actual setup here

QUADRUPLE_WHEEL_CONFIG.register_motors(
	Motor(0, 1000), Motor(1, 1000),
	Motor(2, 1000), Motor(3, 1000)
)

move = SingleAxisAction('move')
rotate = SingleAxisAction('rotate')
pivot = 

left_tape = Sensor(0, 1000)
right_tape = Sensor(1, 1000)
light = Sensor(2, 1000)

# wrapper to make sure it calls and doesn't evaluate on the spot
until_sees_left_tape = 	lambda: left_tape.is_above_threshold()
until_sees_right_tape = 	lambda: right_tape.is_above_threshold()
until_sees_tape = 		lambda: until_sees_left_tape() or until_sees_right_tape()
until_sees_both_tape = 	lambda: until_sees_left_tape() and until_sees_right_tape()

sees_light = lambda: light.is_above_threshold()


def main():
	class D(IntEnum):
		COMPETITION = auto()
		PROTOTYPE = auto()
		DEBUG = auto()
		TEST_1 = auto()
		TEST_2 = auto()
		TEST_3 = auto()

	dispatcher = Dispatcher()
	dispatcher.discover_stanzas()
	match D.TEST_1:
		case D.COMPETITION:
			dispatcher.queue_all().starting_from(stanza_competition_setup)
		case D.PROTOTYPE:
			dispatcher.queue_all().except_stanza(stanza_debug, stanza_competition_setup)
		case D.DEBUG:
			dispatcher.queue_add(stanza_debug)
		case D.TEST_1:
			dispatcher.queue_all()
		case D.TEST_2: 
			pass #...
		case _:
			raise ValueError("Dispatcher: invalid case")
	dispatcher.dispatch() 


# only methods explicitly starting with "stanza" will be dispatched
def _stanza_documentation():
	# hybrid system of classes and function composition (like in math)
	# top-level functions have a "action(direction, condition)" style
	move(forward, until_sees_tape)

	# directions can optionally take a custom speed
	move(backward(0.5), for_time(1000))

	"""
	trying to keep it simple and stupid

	move(forward, for_time(1000))
	"""


# Test functions here
def stanza_debug():
	#stuff
	pass


def stanza_competition_setup():
	#stall().for_time(1000)
	# blah blah wait for light
	pass


main()
