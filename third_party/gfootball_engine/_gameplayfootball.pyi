from __future__ import annotations
import collections.abc
import enum
import typing
__all__: list[str] = ['ControllerInfo', 'ControllerInfoVec', 'FloatVec', 'FormationEntry', 'FormationEntryVec', 'GameConfig', 'GameEnv', 'GameState', 'IntVec', 'PlayerInfo', 'PlayerInfoVec', 'Position', 'ScenarioConfig', 'SharedInfo', 'StringVector', 'Vector3', 'e_BackendAction', 'e_GameMode', 'e_PlayerRole', 'e_RenderingMode', 'e_Team']
class GameState(enum.IntEnum):
    game_created: typing.ClassVar[GameState]
    game_done: typing.ClassVar[GameState]
    game_initiated: typing.ClassVar[GameState]
    game_running: typing.ClassVar[GameState]
    @classmethod
    def __new__(cls, value):
        ...
    def __format__(self, format_spec):
        """
        Convert to a string according to format_spec.
        """
class e_PlayerRole(enum.IntEnum):
    e_PlayerRole_AM: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_CB: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_CF: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_CM: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_DM: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_GK: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_LB: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_LM: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_RB: typing.ClassVar[e_PlayerRole]
    e_PlayerRole_RM: typing.ClassVar[e_PlayerRole]
    @classmethod
    def __new__(cls, value):
        ...
    def __format__(self, format_spec):
        """
        Convert to a string according to format_spec.
        """
class e_RenderingMode(enum.IntEnum):
    e_Disabled: typing.ClassVar[e_RenderingMode]
    e_Offscreen: typing.ClassVar[e_RenderingMode]
    e_Onscreen: typing.ClassVar[e_RenderingMode]
    @classmethod
    def __new__(cls, value):
        ...
    def __format__(self, format_spec):
        """
        Convert to a string according to format_spec.
        """
class e_GameMode(enum.IntEnum):
    e_GameMode_Corner: typing.ClassVar[e_GameMode]
    e_GameMode_FreeKick: typing.ClassVar[e_GameMode]
    e_GameMode_GoalKick: typing.ClassVar[e_GameMode]
    e_GameMode_KickOff: typing.ClassVar[e_GameMode]
    e_GameMode_Normal: typing.ClassVar[e_GameMode]
    e_GameMode_Penalty: typing.ClassVar[e_GameMode]
    e_GameMode_ThrowIn: typing.ClassVar[e_GameMode]
    @classmethod
    def __new__(cls, value):
        ...
    def __format__(self, format_spec):
        """
        Convert to a string according to format_spec.
        """
class e_BackendAction(enum.IntEnum):
    bottom: typing.ClassVar[e_BackendAction]
    bottom_left: typing.ClassVar[e_BackendAction]
    bottom_right: typing.ClassVar[e_BackendAction]
    builtin_ai: typing.ClassVar[e_BackendAction]
    dribble: typing.ClassVar[e_BackendAction]
    high_pass: typing.ClassVar[e_BackendAction]
    idle: typing.ClassVar[e_BackendAction]
    keeper_rush: typing.ClassVar[e_BackendAction]
    left: typing.ClassVar[e_BackendAction]
    long_pass: typing.ClassVar[e_BackendAction]
    pressure: typing.ClassVar[e_BackendAction]
    release_direction: typing.ClassVar[e_BackendAction]
    release_dribble: typing.ClassVar[e_BackendAction]
    release_high_pass: typing.ClassVar[e_BackendAction]
    release_keeper_rush: typing.ClassVar[e_BackendAction]
    release_long_pass: typing.ClassVar[e_BackendAction]
    release_pressure: typing.ClassVar[e_BackendAction]
    release_short_pass: typing.ClassVar[e_BackendAction]
    release_shot: typing.ClassVar[e_BackendAction]
    release_sliding: typing.ClassVar[e_BackendAction]
    release_sprint: typing.ClassVar[e_BackendAction]
    release_switch: typing.ClassVar[e_BackendAction]
    release_team_pressure: typing.ClassVar[e_BackendAction]
    right: typing.ClassVar[e_BackendAction]
    short_pass: typing.ClassVar[e_BackendAction]
    shot: typing.ClassVar[e_BackendAction]
    sliding: typing.ClassVar[e_BackendAction]
    sprint: typing.ClassVar[e_BackendAction]
    switch: typing.ClassVar[e_BackendAction]
    team_pressure: typing.ClassVar[e_BackendAction]
    top: typing.ClassVar[e_BackendAction]
    top_left: typing.ClassVar[e_BackendAction]
    top_right: typing.ClassVar[e_BackendAction]
    @classmethod
    def __new__(cls, value):
        ...
    def __format__(self, format_spec):
        """
        Convert to a string according to format_spec.
        """
class e_Team(enum.IntEnum):
    e_Left: typing.ClassVar[e_Team]
    e_Right: typing.ClassVar[e_Team]
    @classmethod
    def __new__(cls, value):
        ...
    def __format__(self, format_spec):
        """
        Convert to a string according to format_spec.
        """
class FloatVec:
    __hash__: typing.ClassVar[None] = None
    def __bool__(self) -> bool:
        """
        Check whether the list is nonempty
        """
    def __contains__(self, x: typing.SupportsFloat | typing.SupportsIndex) -> bool:
        """
        Return true the container contains ``x``
        """
    @typing.overload
    def __delitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Delete the list elements at index ``i``
        """
    @typing.overload
    def __delitem__(self, arg0: slice) -> None:
        """
        Delete list elements using a slice object
        """
    def __eq__(self, arg0: FloatVec) -> bool:
        ...
    @typing.overload
    def __getitem__(self, s: slice) -> FloatVec:
        """
        Retrieve list elements using a slice object
        """
    @typing.overload
    def __getitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> float:
        ...
    @typing.overload
    def __init__(self) -> None:
        ...
    @typing.overload
    def __init__(self, arg0: FloatVec) -> None:
        """
        Copy constructor
        """
    @typing.overload
    def __init__(self, arg0: collections.abc.Iterable) -> None:
        ...
    def __iter__(self) -> collections.abc.Iterator[float]:
        ...
    def __len__(self) -> int:
        ...
    def __ne__(self, arg0: FloatVec) -> bool:
        ...
    def __repr__(self) -> str:
        """
        Return the canonical string representation of this list.
        """
    @typing.overload
    def __setitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex, arg1: typing.SupportsFloat | typing.SupportsIndex) -> None:
        ...
    @typing.overload
    def __setitem__(self, arg0: slice, arg1: FloatVec) -> None:
        """
        Assign list elements using a slice object
        """
    def append(self, x: typing.SupportsFloat | typing.SupportsIndex) -> None:
        """
        Add an item to the end of the list
        """
    def clear(self) -> None:
        """
        Clear the contents
        """
    def count(self, x: typing.SupportsFloat | typing.SupportsIndex) -> int:
        """
        Return the number of times ``x`` appears in the list
        """
    @typing.overload
    def extend(self, L: FloatVec) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    @typing.overload
    def extend(self, L: collections.abc.Iterable) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    def insert(self, i: typing.SupportsInt | typing.SupportsIndex, x: typing.SupportsFloat | typing.SupportsIndex) -> None:
        """
        Insert an item at a given position.
        """
    @typing.overload
    def pop(self) -> float:
        """
        Remove and return the last item
        """
    @typing.overload
    def pop(self, i: typing.SupportsInt | typing.SupportsIndex) -> float:
        """
        Remove and return the item at index ``i``
        """
    def remove(self, x: typing.SupportsFloat | typing.SupportsIndex) -> None:
        """
        Remove the first item from the list whose value is x. It is an error if there is no such item.
        """
class IntVec:
    __hash__: typing.ClassVar[None] = None
    def __bool__(self) -> bool:
        """
        Check whether the list is nonempty
        """
    def __contains__(self, x: typing.SupportsInt | typing.SupportsIndex) -> bool:
        """
        Return true the container contains ``x``
        """
    @typing.overload
    def __delitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Delete the list elements at index ``i``
        """
    @typing.overload
    def __delitem__(self, arg0: slice) -> None:
        """
        Delete list elements using a slice object
        """
    def __eq__(self, arg0: IntVec) -> bool:
        ...
    @typing.overload
    def __getitem__(self, s: slice) -> IntVec:
        """
        Retrieve list elements using a slice object
        """
    @typing.overload
    def __getitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> int:
        ...
    @typing.overload
    def __init__(self) -> None:
        ...
    @typing.overload
    def __init__(self, arg0: IntVec) -> None:
        """
        Copy constructor
        """
    @typing.overload
    def __init__(self, arg0: collections.abc.Iterable) -> None:
        ...
    def __iter__(self) -> collections.abc.Iterator[int]:
        ...
    def __len__(self) -> int:
        ...
    def __ne__(self, arg0: IntVec) -> bool:
        ...
    def __repr__(self) -> str:
        """
        Return the canonical string representation of this list.
        """
    @typing.overload
    def __setitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex, arg1: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @typing.overload
    def __setitem__(self, arg0: slice, arg1: IntVec) -> None:
        """
        Assign list elements using a slice object
        """
    def append(self, x: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Add an item to the end of the list
        """
    def clear(self) -> None:
        """
        Clear the contents
        """
    def count(self, x: typing.SupportsInt | typing.SupportsIndex) -> int:
        """
        Return the number of times ``x`` appears in the list
        """
    @typing.overload
    def extend(self, L: IntVec) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    @typing.overload
    def extend(self, L: collections.abc.Iterable) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    def insert(self, i: typing.SupportsInt | typing.SupportsIndex, x: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Insert an item at a given position.
        """
    @typing.overload
    def pop(self) -> int:
        """
        Remove and return the last item
        """
    @typing.overload
    def pop(self, i: typing.SupportsInt | typing.SupportsIndex) -> int:
        """
        Remove and return the item at index ``i``
        """
    def remove(self, x: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Remove the first item from the list whose value is x. It is an error if there is no such item.
        """
class StringVector:
    __hash__: typing.ClassVar[None] = None
    def __bool__(self) -> bool:
        """
        Check whether the list is nonempty
        """
    def __contains__(self, x: str) -> bool:
        """
        Return true the container contains ``x``
        """
    @typing.overload
    def __delitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Delete the list elements at index ``i``
        """
    @typing.overload
    def __delitem__(self, arg0: slice) -> None:
        """
        Delete list elements using a slice object
        """
    def __eq__(self, arg0: StringVector) -> bool:
        ...
    @typing.overload
    def __getitem__(self, s: slice) -> StringVector:
        """
        Retrieve list elements using a slice object
        """
    @typing.overload
    def __getitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> str:
        ...
    @typing.overload
    def __init__(self) -> None:
        ...
    @typing.overload
    def __init__(self, arg0: StringVector) -> None:
        """
        Copy constructor
        """
    @typing.overload
    def __init__(self, arg0: collections.abc.Iterable) -> None:
        ...
    def __iter__(self) -> collections.abc.Iterator[str]:
        ...
    def __len__(self) -> int:
        ...
    def __ne__(self, arg0: StringVector) -> bool:
        ...
    def __repr__(self) -> str:
        """
        Return the canonical string representation of this list.
        """
    @typing.overload
    def __setitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex, arg1: str) -> None:
        ...
    @typing.overload
    def __setitem__(self, arg0: slice, arg1: StringVector) -> None:
        """
        Assign list elements using a slice object
        """
    def append(self, x: str) -> None:
        """
        Add an item to the end of the list
        """
    def clear(self) -> None:
        """
        Clear the contents
        """
    def count(self, x: str) -> int:
        """
        Return the number of times ``x`` appears in the list
        """
    @typing.overload
    def extend(self, L: StringVector) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    @typing.overload
    def extend(self, L: collections.abc.Iterable) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    def insert(self, i: typing.SupportsInt | typing.SupportsIndex, x: str) -> None:
        """
        Insert an item at a given position.
        """
    @typing.overload
    def pop(self) -> str:
        """
        Remove and return the last item
        """
    @typing.overload
    def pop(self, i: typing.SupportsInt | typing.SupportsIndex) -> str:
        """
        Remove and return the item at index ``i``
        """
    def remove(self, x: str) -> None:
        """
        Remove the first item from the list whose value is x. It is an error if there is no such item.
        """
class Position:
    def __getitem__(self, index: typing.SupportsInt | typing.SupportsIndex) -> float:
        ...
    def __init__(self) -> None:
        ...
    def __str__(self) -> str:
        ...
class PlayerInfo:
    def __init__(self) -> None:
        ...
    @property
    def designated_player(self) -> bool:
        ...
    @property
    def direction(self) -> Position:
        ...
    @property
    def has_card(self) -> bool:
        ...
    @property
    def is_active(self) -> bool:
        ...
    @property
    def position(self) -> Position:
        ...
    @property
    def role(self) -> e_PlayerRole:
        ...
    @property
    def tired_factor(self) -> float:
        ...
class PlayerInfoVec:
    __hash__: typing.ClassVar[None] = None
    def __bool__(self) -> bool:
        """
        Check whether the list is nonempty
        """
    def __contains__(self, x: PlayerInfo) -> bool:
        """
        Return true the container contains ``x``
        """
    @typing.overload
    def __delitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Delete the list elements at index ``i``
        """
    @typing.overload
    def __delitem__(self, arg0: slice) -> None:
        """
        Delete list elements using a slice object
        """
    def __eq__(self, arg0: PlayerInfoVec) -> bool:
        ...
    @typing.overload
    def __getitem__(self, s: slice) -> PlayerInfoVec:
        """
        Retrieve list elements using a slice object
        """
    @typing.overload
    def __getitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> PlayerInfo:
        ...
    @typing.overload
    def __init__(self) -> None:
        ...
    @typing.overload
    def __init__(self, arg0: PlayerInfoVec) -> None:
        """
        Copy constructor
        """
    @typing.overload
    def __init__(self, arg0: collections.abc.Iterable) -> None:
        ...
    def __iter__(self) -> collections.abc.Iterator[PlayerInfo]:
        ...
    def __len__(self) -> int:
        ...
    def __ne__(self, arg0: PlayerInfoVec) -> bool:
        ...
    @typing.overload
    def __setitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex, arg1: PlayerInfo) -> None:
        ...
    @typing.overload
    def __setitem__(self, arg0: slice, arg1: PlayerInfoVec) -> None:
        """
        Assign list elements using a slice object
        """
    def append(self, x: PlayerInfo) -> None:
        """
        Add an item to the end of the list
        """
    def clear(self) -> None:
        """
        Clear the contents
        """
    def count(self, x: PlayerInfo) -> int:
        """
        Return the number of times ``x`` appears in the list
        """
    @typing.overload
    def extend(self, L: PlayerInfoVec) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    @typing.overload
    def extend(self, L: collections.abc.Iterable) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    def insert(self, i: typing.SupportsInt | typing.SupportsIndex, x: PlayerInfo) -> None:
        """
        Insert an item at a given position.
        """
    @typing.overload
    def pop(self) -> PlayerInfo:
        """
        Remove and return the last item
        """
    @typing.overload
    def pop(self, i: typing.SupportsInt | typing.SupportsIndex) -> PlayerInfo:
        """
        Remove and return the item at index ``i``
        """
    def remove(self, x: PlayerInfo) -> None:
        """
        Remove the first item from the list whose value is x. It is an error if there is no such item.
        """
class ControllerInfo:
    def __init__(self, controlled_player: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def controlled_player(self) -> int:
        ...
class ControllerInfoVec:
    __hash__: typing.ClassVar[None] = None
    def __bool__(self) -> bool:
        """
        Check whether the list is nonempty
        """
    def __contains__(self, x: ControllerInfo) -> bool:
        """
        Return true the container contains ``x``
        """
    @typing.overload
    def __delitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Delete the list elements at index ``i``
        """
    @typing.overload
    def __delitem__(self, arg0: slice) -> None:
        """
        Delete list elements using a slice object
        """
    def __eq__(self, arg0: ControllerInfoVec) -> bool:
        ...
    @typing.overload
    def __getitem__(self, s: slice) -> ControllerInfoVec:
        """
        Retrieve list elements using a slice object
        """
    @typing.overload
    def __getitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> ControllerInfo:
        ...
    @typing.overload
    def __init__(self) -> None:
        ...
    @typing.overload
    def __init__(self, arg0: ControllerInfoVec) -> None:
        """
        Copy constructor
        """
    @typing.overload
    def __init__(self, arg0: collections.abc.Iterable) -> None:
        ...
    def __iter__(self) -> collections.abc.Iterator[ControllerInfo]:
        ...
    def __len__(self) -> int:
        ...
    def __ne__(self, arg0: ControllerInfoVec) -> bool:
        ...
    @typing.overload
    def __setitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex, arg1: ControllerInfo) -> None:
        ...
    @typing.overload
    def __setitem__(self, arg0: slice, arg1: ControllerInfoVec) -> None:
        """
        Assign list elements using a slice object
        """
    def append(self, x: ControllerInfo) -> None:
        """
        Add an item to the end of the list
        """
    def clear(self) -> None:
        """
        Clear the contents
        """
    def count(self, x: ControllerInfo) -> int:
        """
        Return the number of times ``x`` appears in the list
        """
    @typing.overload
    def extend(self, L: ControllerInfoVec) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    @typing.overload
    def extend(self, L: collections.abc.Iterable) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    def insert(self, i: typing.SupportsInt | typing.SupportsIndex, x: ControllerInfo) -> None:
        """
        Insert an item at a given position.
        """
    @typing.overload
    def pop(self) -> ControllerInfo:
        """
        Remove and return the last item
        """
    @typing.overload
    def pop(self, i: typing.SupportsInt | typing.SupportsIndex) -> ControllerInfo:
        """
        Remove and return the item at index ``i``
        """
    def remove(self, x: ControllerInfo) -> None:
        """
        Remove the first item from the list whose value is x. It is an error if there is no such item.
        """
class SharedInfo:
    def __init__(self) -> None:
        ...
    @property
    def ball_direction(self) -> Position:
        ...
    @property
    def ball_owned_player(self) -> int:
        ...
    @property
    def ball_owned_team(self) -> int:
        ...
    @property
    def ball_position(self) -> Position:
        ...
    @property
    def ball_rotation(self) -> Position:
        ...
    @property
    def game_mode(self) -> e_GameMode:
        ...
    @property
    def is_in_play(self) -> bool:
        ...
    @property
    def left_controllers(self) -> ControllerInfoVec:
        ...
    @property
    def left_goals(self) -> int:
        ...
    @property
    def left_team(self) -> PlayerInfoVec:
        ...
    @property
    def right_controllers(self) -> ControllerInfoVec:
        ...
    @property
    def right_goals(self) -> int:
        ...
    @property
    def right_team(self) -> PlayerInfoVec:
        ...
    @property
    def step(self) -> int:
        ...
class Vector3:
    def __getitem__(self, index: typing.SupportsInt | typing.SupportsIndex) -> float:
        ...
    def __init__(self, x: typing.SupportsFloat | typing.SupportsIndex, y: typing.SupportsFloat | typing.SupportsIndex, z: typing.SupportsFloat | typing.SupportsIndex) -> None:
        ...
    def __setitem__(self, index: typing.SupportsInt | typing.SupportsIndex, value: typing.SupportsFloat | typing.SupportsIndex) -> None:
        ...
class FormationEntry:
    controllable: bool
    lazy: bool
    def __init__(self, x: typing.SupportsFloat | typing.SupportsIndex, y: typing.SupportsFloat | typing.SupportsIndex, role: e_PlayerRole, lazy: bool, controllable: bool) -> None:
        ...
    @property
    def position(self) -> Vector3:
        ...
    @property
    def role(self) -> e_PlayerRole:
        ...
class FormationEntryVec:
    __hash__: typing.ClassVar[None] = None
    def __bool__(self) -> bool:
        """
        Check whether the list is nonempty
        """
    def __contains__(self, x: FormationEntry) -> bool:
        """
        Return true the container contains ``x``
        """
    @typing.overload
    def __delitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        """
        Delete the list elements at index ``i``
        """
    @typing.overload
    def __delitem__(self, arg0: slice) -> None:
        """
        Delete list elements using a slice object
        """
    def __eq__(self, arg0: FormationEntryVec) -> bool:
        ...
    @typing.overload
    def __getitem__(self, s: slice) -> FormationEntryVec:
        """
        Retrieve list elements using a slice object
        """
    @typing.overload
    def __getitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> FormationEntry:
        ...
    @typing.overload
    def __init__(self) -> None:
        ...
    @typing.overload
    def __init__(self, arg0: FormationEntryVec) -> None:
        """
        Copy constructor
        """
    @typing.overload
    def __init__(self, arg0: collections.abc.Iterable) -> None:
        ...
    def __iter__(self) -> collections.abc.Iterator[FormationEntry]:
        ...
    def __len__(self) -> int:
        ...
    def __ne__(self, arg0: FormationEntryVec) -> bool:
        ...
    @typing.overload
    def __setitem__(self, arg0: typing.SupportsInt | typing.SupportsIndex, arg1: FormationEntry) -> None:
        ...
    @typing.overload
    def __setitem__(self, arg0: slice, arg1: FormationEntryVec) -> None:
        """
        Assign list elements using a slice object
        """
    def append(self, x: FormationEntry) -> None:
        """
        Add an item to the end of the list
        """
    def clear(self) -> None:
        """
        Clear the contents
        """
    def count(self, x: FormationEntry) -> int:
        """
        Return the number of times ``x`` appears in the list
        """
    @typing.overload
    def extend(self, L: FormationEntryVec) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    @typing.overload
    def extend(self, L: collections.abc.Iterable) -> None:
        """
        Extend the list by appending all the items in the given list
        """
    def insert(self, i: typing.SupportsInt | typing.SupportsIndex, x: FormationEntry) -> None:
        """
        Insert an item at a given position.
        """
    @typing.overload
    def pop(self) -> FormationEntry:
        """
        Remove and return the last item
        """
    @typing.overload
    def pop(self, i: typing.SupportsInt | typing.SupportsIndex) -> FormationEntry:
        """
        Remove and return the item at index ``i``
        """
    def remove(self, x: FormationEntry) -> None:
        """
        Remove the first item from the list whose value is x. It is an error if there is no such item.
        """
class GameConfig:
    render: bool
    @staticmethod
    def make() -> GameConfig:
        ...
    @property
    def physics_steps_per_frame(self) -> int:
        ...
    @physics_steps_per_frame.setter
    def physics_steps_per_frame(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def render_resolution_x(self) -> int:
        ...
    @render_resolution_x.setter
    def render_resolution_x(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def render_resolution_y(self) -> int:
        ...
    @render_resolution_y.setter
    def render_resolution_y(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
class ScenarioConfig:
    ball_position: Vector3
    control_all_players: bool
    deterministic: bool
    end_episode_on_out_of_play: bool
    end_episode_on_possession_change: bool
    end_episode_on_score: bool
    left_team: FormationEntryVec
    offsides: bool
    real_time: bool
    reverse_team_processing: bool
    right_team: FormationEntryVec
    use_magnet: bool
    @staticmethod
    def make() -> ScenarioConfig:
        ...
    @property
    def controllable_left_players(self) -> int:
        ...
    @property
    def controllable_right_players(self) -> int:
        ...
    @property
    def dynamic_player_selection(self) -> bool:
        ...
    @property
    def game_duration(self) -> int:
        ...
    @game_duration.setter
    def game_duration(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def game_engine_random_seed(self) -> int:
        ...
    @game_engine_random_seed.setter
    def game_engine_random_seed(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def left_agents(self) -> int:
        ...
    @left_agents.setter
    def left_agents(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def left_team_difficulty(self) -> float:
        ...
    @left_team_difficulty.setter
    def left_team_difficulty(self, arg0: typing.SupportsFloat | typing.SupportsIndex) -> None:
        ...
    @property
    def right_agents(self) -> int:
        ...
    @right_agents.setter
    def right_agents(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def right_team_difficulty(self) -> float:
        ...
    @right_team_difficulty.setter
    def right_team_difficulty(self, arg0: typing.SupportsFloat | typing.SupportsIndex) -> None:
        ...
    @property
    def second_half(self) -> int:
        ...
    @second_half.setter
    def second_half(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
class GameEnv:
    config: ScenarioConfig
    game_config: GameConfig
    state: GameState
    def __init__(self) -> None:
        ...
    def get_frame(self) -> bytes:
        ...
    def get_info(self) -> SharedInfo:
        ...
    def get_state(self, to_pickle: bytes) -> bytes:
        ...
    def perform_action(self, action: typing.SupportsInt | typing.SupportsIndex, left_team: bool, player: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    def render(self, swap_buffer: bool) -> None:
        ...
    def reset(self, config: ScenarioConfig, init_animation: bool) -> None:
        ...
    def set_state(self, state: bytes) -> bytes:
        ...
    def start_game(self) -> None:
        ...
    def step(self) -> None:
        ...
    def sticky_action_state(self, action: typing.SupportsInt | typing.SupportsIndex, left_team: bool, player: typing.SupportsInt | typing.SupportsIndex) -> bool:
        ...
    def tracker_setup(self, start: typing.SupportsInt | typing.SupportsIndex, end: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
    @property
    def waiting_for_game_count(self) -> int:
        ...
    @waiting_for_game_count.setter
    def waiting_for_game_count(self, arg0: typing.SupportsInt | typing.SupportsIndex) -> None:
        ...
