#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

import copy
import time
from dataclasses import dataclass
from enum import IntEnum, auto, global_enum
from abc import ABC, abstractmethod
from typing import Callable

# ONLY NEEDED FOR PYLANCE
from typing import Self, TYPE_CHECKING

@dataclass
class Debugger:
	type: str
	system_name: str

	def debug(self, message: str):
		print(f"{self.type}: {self.system_name}: " + message)


# Basic component classes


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


class Verdict: pass # purely for reference
class Continue(Verdict): pass # allow next appendage
@dataclass
class Skip(Verdict): 
	value: int # skip next, usually for conditions
class Resume(Verdict): pass # stop skip
class Break(Verdict): pass # break whole cycle

@dataclass
class Appendage(ABC):
	@abstractmethod
	def execute(self) -> Verdict:
		pass


@dataclass
class ActionAppendage(Appendage):
	motors: list[Motor]
	coordinate: Coordinate

	def execute(self) -> Verdict:
		for index, motor in enumerate(self.motors):
			motor.set_direction(self.coordinate.units[index])
		return Continue()


@dataclass
class ConditionAppendage(Appendage):
	condition: Callable[[], bool]
	skip: int = 1

	def execute(self) -> Verdict:
		if self.condition():
			return Continue()
		return Skip(self.skip)


@dataclass
class ConditionEscapeAppendage(Appendage):
	def execute(self) -> Verdict:
		return Continue()


@dataclass
class RecursiveAppendage(Appendage):
	command: Callable[[int], "CommandChain"]
	dir: int

	def execute(self) -> Verdict:
		self.command(self.dir)
		return Continue()


@dataclass
class KillAppendage(Appendage):
	def execute(self) -> Verdict:
		return Break()


class CommandChain:
	debugger =  Debugger('DEBUG','CommandChain')
	debug = False
	cycle_frequency = 100

	motors: list[Motor]

	appendages: list[Appendage] = []
	time: float = 0.0
	cycles: int = 0
	return_value: None | int | float = None

	def __init__(self, debug = False, cycle_frequency = 100):
		self.debug = debug
		self.cycle_frequency = cycle_frequency

	def _circulate(self, appendage: Appendage):
		self.appendages.append(appendage)

	def _debug(self, debug_message: str):
		if self.debug:
			self.debugger.debug(debug_message)

	def coordinate(self, coordinate: Coordinate) -> Self:
		self._circulate(ActionAppendage(self.motors, coordinate))
		return self
	
	def run(self, command: Callable[[int], Self], dir: int) -> Self:
		self._circulate(RecursiveAppendage(command, dir))
		return self
	
	def kill(self) -> Self:
		self._circulate(KillAppendage())
		return self
	
	def when(self, condition: Callable[[], bool]) -> Self:
		self._circulate(ConditionAppendage(condition))
		return self
	
	def then(self) -> Self:
		self._circulate(ConditionEscapeAppendage())
		return self

	def kill_if(self, condition: Callable[[], bool]) -> Self:
		self.when(condition)
		self._circulate(KillAppendage())
		self.then()
		return self

	def until(self, condition: Callable[[], bool]) -> Self:
		self.kill_if(condition)
		return self

	def for_time(self, time: int) -> Self:
		self.kill_if(lambda: self.time > time)
		return self	

	def verify_lifecycle(self):
		appendages = iter(self.appendages)
		has_kill = False
		valid_conditions = True
		for app in appendages:
			self._debug(f'verifying {app.__class__}')
			app_type = type(app)

			if app_type is ConditionAppendage:
				if valid_conditions:
					self._debug("encountered condition appendage")
					valid_conditions = False
					continue
				else: 
					raise ValueError("CommandChain Error: nested conditions are not supported yet")
			
			if app_type is ConditionEscapeAppendage:
				self._debug("resolved condition appendage")
				valid_conditions = True
		
			if app_type is KillAppendage:
				has_kill = True
		
		if not has_kill:
			self._debug("added kill safeguard on indefinite command line")
			self.kill() # guarentees that the command line will stop

		if valid_conditions:
			self._debug("VERIFIED LIFECYLE SUCCESSFULLY")
			return
		else:
			raise ValueError(
				"CommandChain Error: .when (CondiitonAppendage) is not closed with a "
				".then (ConditionEscapeAppendage)"
			)
	
	def run_cycle(self, app_list: list[Appendage]) -> bool:
		appendages = iter(app_list)
		for appendage in appendages:
			verdict = appendage.execute()
			self._debug(f"{appendage.__class__.__name__} verdict {verdict.__class__.__name__}")
			match verdict:
				case Skip():
					for i in range(verdict.value):
						skipped = next(appendages) #consumes the next
						self._debug(f"{skipped.__class__.__name__} was skipped")
				case Break():
					return False
		return True

	def initiate_lifecycle(self):
		self.time = 0
		self.cycles = 0

		start_time = time.perf_counter()

		alive = True
		while alive:
			self._debug(f"running cycle {self.cycles}")
			alive = self.run_cycle(self.appendages)

			self.time += self.cycle_frequency
			self.cycles += 1

			if alive:
				time.sleep(self.cycle_frequency / 1000)
		self._debug("CYCLE BROKEN")

		end_time = time.perf_counter()
		self.time = end_time - start_time

	def request_lifecycle(self):
		self.verify_lifecycle()
		return self.initiate_lifecycle()

	def get_runtime(self) -> float:
		self.request_lifecycle()
		self.return_value = self.time
		return self.return_value
	
	def get_cycles(self) -> int:
		self.request_lifecycle()
		self.return_value = self.cycles
		return self.return_value

	def __del__(self):
		if type(self.return_value) is None:
			self.request_lifecycle()


class Action():
	coordinates: list[Coordinate]

	def __call__(self, dir: int) -> CommandChain:
		return CommandChain().coordinate(self.coordinates[dir])


class WheelConfig:
	def __init__(self, wheels: int, **configs: list[Coordinate]):
		self.wheels = wheels
		self.configs = configs

	def find_action_method(self, action_name: str) -> Action:
		for method_name, method in globals().items():
			if method_name == '_action_shell_' + action_name:
				return method
		raise NameError(f"action method {action_name} not found")

	def extend(self, **configs: list[Coordinate]) -> Self:
		self_copy = copy.deepcopy(self)
		self_copy.configs = self_copy.configs | configs
		return self_copy

	def register_motors(self, *motors: Motor):
		assert len(motors) == self.wheels
		CommandChain.motors = list(motors)

		for action_name, coordinates in self.configs.items():
			action = self.find_action_method(action_name)

			for coordinate in coordinates:
				action.coordinates = coordinate.expand()


class Dispatcher:
	process = Debugger('PROCESS','Dispatcher')

	def _log_process(self, log: str):
		self.process.debug(log)

	stanzas: list[Callable[[], None]] = []
	queue: list[Callable[[], None]] = []

	def discover_stanzas(self):
		for name, method in globals().items():
			if name.startswith("stanza_"):
				self.stanzas.append(method)
		self._log_process(f"discovered {len(self.stanzas)} stanzas in total")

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
		self._log_process(f"added {len(self.stanzas)} stanzas to queue")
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
			self._log_process(f"running stanza {index}, \"{stanza.__name__}\" ")
			
			s_start_time = get_time()
			stanza()
			s_end_time = get_time()

			self._log_process(f"finished stanza {index}, \"{stanza.__name__}\" "
				  f"in {s_end_time - s_start_time:0.2f} seconds")
		d_end_time = get_time()

		self._log_process(f"dispatcher finished all {len(self.queue)} stanzas "
			  f"in {d_end_time - d_start_time:0.2f} seconds")


# define "shell" functions and inject wheel data (probably not Pythonic)
_action_shell_move = Action()
_action_shell_rotate = Action()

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

left_tape = Sensor(0, 1000)
right_tape = Sensor(1, 1000)
light = Sensor(2, 1000)

# wrapper to make sure it calls and doesn't evaluate
sees_left_tape = 	lambda: left_tape.is_above_threshold()
sees_right_tape = 	lambda: right_tape.is_above_threshold()
sees_tape = 		lambda: sees_left_tape() or sees_right_tape()
sees_both_tape = 	lambda: sees_left_tape() and sees_right_tape()

sees_light = lambda: light.is_above_threshold()

# wrap functions in callable form
move = lambda dir: _action_shell_move(dir)
rotate = lambda dir: _action_shell_rotate(dir)

# define custom functions with foundational ones
stall = lambda: CommandChain().coordinate(Coordinate(0, None, [0,0,0,0]))

move_corrected = lambda dir: (
	move(dir).when(sees_left_tape).run(rotate, LEFT).for_time(100).then()
			 .when(sees_right_tape).run(rotate, RIGHT).for_time(100).then()
)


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


# "stanzas" are dynamically discovered and dispatched so don't disconcert yourself
# only methods explicitly starting with "stanza" will be dispatched
def _stanza_example():
	# This system uses method chaining, daresay "function composition"
	# Action and Appendages will run in the order they're placed
	# Examples here
	move(FORWARD)
	rotate(LEFT).until(sees_right_tape)
	move(FORWARD).for_time(1000)
	stall().for_time(1000)
	# Multiple endings can be appended to act as a failsafe
	move_corrected(FORWARD).until(sees_both_tape).for_time(5000)
	# for_time() + get_runtime() looks useless, but it can set a minimum and maximum runtime
	if move_corrected(LEFT).until(sees_tape).for_time(1000).get_runtime() < 100:
		pass


# Test functions here
def stanza_debug():
	# you can modify default settings
	CommandChain.debug = True
	CommandChain.cycle_frequency = 300

	move(FORWARD).for_time(10000)
	return
	print(
		f"runtime = "
		f"{
			CommandChain( # or for specific instances
				#debug=True,
				#cycle_frequency=100
			)
			.coordinate(Coordinate(0, None, [1,1,1,1]))
			.for_time(3000)
			.get_runtime():.2f}"
	)


def stanza_competition_setup():
	stall().for_time(1000)
	# blah blah wait for light
	pass


main()
