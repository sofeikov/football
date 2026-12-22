// Copyright 2019 Google LLC & Bastiaan Konings
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#undef NDEBUG
#include "src/game_env.hpp"

#include <pybind11/native_enum.h>
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl_bind.h>
#include <pybind11/typing.h>

#include <algorithm>
#include <cmath>
#include <deque>
#include <string>
#include <vector>

namespace py = pybind11;

// These containers are passed to Python by reference: a change that Python
// makes (for example ScenarioConfig.left_team.append) changes the C++ object.
PYBIND11_MAKE_OPAQUE(std::vector<float>)
PYBIND11_MAKE_OPAQUE(std::vector<int>)
PYBIND11_MAKE_OPAQUE(std::vector<std::string>)
PYBIND11_MAKE_OPAQUE(std::vector<PlayerInfo>)
PYBIND11_MAKE_OPAQUE(std::vector<ControllerInfo>)
PYBIND11_MAKE_OPAQUE(std::deque<FormationEntry>)

namespace {

// Checks the index of a 3-element coordinate. The engine stops the process
// for an index that is out of range, thus Python gets an IndexError before
// the call.
int CoordIndex(int index) {
  if (index < 0 || index > 2) {
    throw py::index_error("coordinate index out of range");
  }
  return index;
}

// Checks the index of a list. A negative index counts from the end.
size_t ListIndex(py::ssize_t index, size_t size) {
  if (index < 0) {
    index += static_cast<py::ssize_t>(size);
  }
  if (index < 0 || static_cast<size_t>(index) >= size) {
    throw py::index_error("list index out of range");
  }
  return static_cast<size_t>(index);
}

// The data of all players of a team as NumPy arrays. One call is much faster
// than a Python loop over the players and their attributes.
py::dict PlayersToArrays(const std::vector<PlayerInfo>& players) {
  const py::ssize_t count = players.size();
  py::array_t<double> position({count, py::ssize_t{2}});
  py::array_t<double> direction({count, py::ssize_t{2}});
  py::array_t<double> tired_factor(count);
  py::array_t<bool> active(count);
  py::array_t<bool> yellow_card(count);
  py::array_t<int64_t> role(count);
  int designated_player = -1;
  for (py::ssize_t i = 0; i < count; i++) {
    const PlayerInfo& player = players[i];
    for (int coordinate = 0; coordinate < 2; coordinate++) {
      position.mutable_at(i, coordinate) =
          player.player_position.env_coord(coordinate);
      direction.mutable_at(i, coordinate) =
          player.player_direction.env_coord(coordinate);
    }
    tired_factor.mutable_at(i) = player.tired_factor;
    active.mutable_at(i) = player.is_active;
    yellow_card.mutable_at(i) = player.has_card;
    role.mutable_at(i) = player.role;
    if (player.designated_player) {
      designated_player = i;
    }
  }
  py::dict result;
  result["position"] = position;
  result["direction"] = direction;
  result["tired_factor"] = tired_factor;
  result["active"] = active;
  result["yellow_card"] = yellow_card;
  result["role"] = role;
  result["designated_player"] = designated_player;
  return result;
}

// Sets the pixels of a one-channel image that are at the given points
// [x0, y0, x1, y1, ...]. The limits are the coordinates of the image borders.
void MarkPoints(py::array_t<uint8_t> frame,
                const py::array_t<double, py::array::c_style>& points,
                uint8_t value, double x_min, double x_max, double y_min,
                double y_max) {
  auto pixels = frame.mutable_unchecked<2>();
  const auto coordinates = points.unchecked<1>();
  const py::ssize_t height = pixels.shape(0);
  const py::ssize_t width = pixels.shape(1);
  for (py::ssize_t i = 0; i + 1 < coordinates.shape(0); i += 2) {
    if (!std::isfinite(coordinates(i)) || !std::isfinite(coordinates(i + 1))) {
      throw py::value_error("the coordinates of a point must be finite");
    }
    // The limits apply before the conversion: a large number does not fit in an
    // integer.
    const double x = (coordinates(i) - x_min) / (x_max - x_min) * width;
    const double y = (coordinates(i + 1) - y_min) / (y_max - y_min) * height;
    pixels(static_cast<py::ssize_t>(std::clamp<double>(y, 0, height - 1)),
           static_cast<py::ssize_t>(std::clamp<double>(x, 0, width - 1))) =
        value;
  }
}

// Binds a list of objects. Python gets a reference to an element, not a copy,
// thus no function of the list may remove or move an element: py::bind_vector
// is not used, because it has such functions (clear, pop, insert, and append
// for a std::vector). The iterator of Python uses __getitem__ with an index,
// thus it stays valid if the list grows during the iteration.
template <typename List>
py::class_<List> BindObjectList(py::module_& m, const char* name) {
  return py::class_<List>(m, name)
      .def("__len__", [](const List& list) { return list.size(); })
      .def(
          "__getitem__",
          [](List& list, py::ssize_t index) -> typename List::value_type& {
            return list[ListIndex(index, list.size())];
          },
          py::arg("index"), py::return_value_policy::reference_internal)
      .def("__iter__", [](const py::object& self) {
        using Iterator = py::typing::Iterator<typename List::value_type>;
        PyObject* iterator = PySeqIter_New(self.ptr());
        if (iterator == nullptr) {
          throw py::error_already_set();
        }
        return py::reinterpret_steal<Iterator>(iterator);
      });
}

}  // namespace

PYBIND11_MODULE(_gameplayfootball, m) {
  // noconvert: a converted copy of the frame would lose the result.
  m.def("mark_points", &MarkPoints, py::arg("frame").noconvert(),
        py::arg("points"), py::arg("value"), py::arg("x_min"),
        py::arg("x_max"), py::arg("y_min"), py::arg("y_max"));

  // The enumerations are Python enum.IntEnum classes. They must be registered
  // before the classes that have members of these types.
  py::native_enum<GameState>(m, "GameState", "enum.IntEnum")
      .value("game_created", GameState::game_created)
      .value("game_initiated", GameState::game_initiated)
      .value("game_running", GameState::game_running)
      .value("game_done", GameState::game_done)
      .finalize();

  py::native_enum<e_PlayerRole>(m, "e_PlayerRole", "enum.IntEnum")
      .value("e_PlayerRole_GK", e_PlayerRole::e_PlayerRole_GK)
      .value("e_PlayerRole_CB", e_PlayerRole::e_PlayerRole_CB)
      .value("e_PlayerRole_LB", e_PlayerRole::e_PlayerRole_LB)
      .value("e_PlayerRole_RB", e_PlayerRole::e_PlayerRole_RB)
      .value("e_PlayerRole_DM", e_PlayerRole::e_PlayerRole_DM)
      .value("e_PlayerRole_CM", e_PlayerRole::e_PlayerRole_CM)
      .value("e_PlayerRole_LM", e_PlayerRole::e_PlayerRole_LM)
      .value("e_PlayerRole_RM", e_PlayerRole::e_PlayerRole_RM)
      .value("e_PlayerRole_AM", e_PlayerRole::e_PlayerRole_AM)
      .value("e_PlayerRole_CF", e_PlayerRole::e_PlayerRole_CF)
      .finalize();

  py::native_enum<e_RenderingMode>(m, "e_RenderingMode", "enum.IntEnum")
      .value("e_Disabled", e_RenderingMode::e_Disabled)
      .value("e_Onscreen", e_RenderingMode::e_Onscreen)
      .value("e_Offscreen", e_RenderingMode::e_Offscreen)
      .finalize();

  py::native_enum<e_GameMode>(m, "e_GameMode", "enum.IntEnum")
      .value("e_GameMode_Normal", e_GameMode::e_GameMode_Normal)
      .value("e_GameMode_KickOff", e_GameMode::e_GameMode_KickOff)
      .value("e_GameMode_GoalKick", e_GameMode::e_GameMode_GoalKick)
      .value("e_GameMode_FreeKick", e_GameMode::e_GameMode_FreeKick)
      .value("e_GameMode_Corner", e_GameMode::e_GameMode_Corner)
      .value("e_GameMode_ThrowIn", e_GameMode::e_GameMode_ThrowIn)
      .value("e_GameMode_Penalty", e_GameMode::e_GameMode_Penalty)
      .finalize();

  py::native_enum<Action>(m, "e_BackendAction", "enum.IntEnum")
      .value("idle", Action::game_idle)
      .value("left", Action::game_left)
      .value("top_left", Action::game_top_left)
      .value("top", Action::game_top)
      .value("top_right", Action::game_top_right)
      .value("right", Action::game_right)
      .value("bottom_right", Action::game_bottom_right)
      .value("bottom", Action::game_bottom)
      .value("bottom_left", Action::game_bottom_left)
      .value("long_pass", Action::game_long_pass)
      .value("high_pass", Action::game_high_pass)
      .value("short_pass", Action::game_short_pass)
      .value("shot", Action::game_shot)
      .value("keeper_rush", Action::game_keeper_rush)
      .value("sliding", Action::game_sliding)
      .value("pressure", Action::game_pressure)
      .value("team_pressure", Action::game_team_pressure)
      .value("switch", Action::game_switch)
      .value("sprint", Action::game_sprint)
      .value("dribble", Action::game_dribble)
      .value("release_direction", Action::game_release_direction)
      .value("release_long_pass", Action::game_release_long_pass)
      .value("release_high_pass", Action::game_release_high_pass)
      .value("release_short_pass", Action::game_release_short_pass)
      .value("release_shot", Action::game_release_shot)
      .value("release_keeper_rush", Action::game_release_keeper_rush)
      .value("release_sliding", Action::game_release_sliding)
      .value("release_pressure", Action::game_release_pressure)
      .value("release_team_pressure", Action::game_release_team_pressure)
      .value("release_switch", Action::game_release_switch)
      .value("release_sprint", Action::game_release_sprint)
      .value("release_dribble", Action::game_release_dribble)
      .value("builtin_ai", Action::game_builtin_ai)
      .finalize();

  py::native_enum<e_Team>(m, "e_Team", "enum.IntEnum")
      .value("e_Left", e_Team::e_Left)
      .value("e_Right", e_Team::e_Right)
      .finalize();

  py::bind_vector<std::vector<float>>(m, "FloatVec");
  py::bind_vector<std::vector<int>>(m, "IntVec");
  py::bind_vector<std::vector<std::string>>(m, "StringVector");

  py::class_<Position>(m, "Position")
      .def(py::init<>())
      .def("__getitem__",
           [](const Position& p, int index) {
             return p.env_coord(CoordIndex(index));
           },
           py::arg("index"))
      .def("__str__", &Position::debug);

  py::class_<PlayerInfo>(m, "PlayerInfo")
      .def(py::init<>())
      .def_readonly("position", &PlayerInfo::player_position)
      .def_readonly("direction", &PlayerInfo::player_direction)
      .def_readonly("tired_factor", &PlayerInfo::tired_factor)
      .def_readonly("has_card", &PlayerInfo::has_card)
      .def_readonly("is_active", &PlayerInfo::is_active)
      .def_readonly("role", &PlayerInfo::role)
      .def_readonly("designated_player", &PlayerInfo::designated_player);
  BindObjectList<std::vector<PlayerInfo>>(m, "PlayerInfoVec")
      .def("to_arrays", &PlayersToArrays);

  py::class_<ControllerInfo>(m, "ControllerInfo")
      .def(py::init<int>(), py::arg("controlled_player"))
      .def_readonly("controlled_player", &ControllerInfo::controlled_player);
  BindObjectList<std::vector<ControllerInfo>>(m, "ControllerInfoVec");

  py::class_<SharedInfo>(m, "SharedInfo")
      .def(py::init<>())
      .def_readonly("ball_position", &SharedInfo::ball_position)
      .def_readonly("ball_rotation", &SharedInfo::ball_rotation)
      .def_readonly("ball_direction", &SharedInfo::ball_direction)
      .def_readonly("left_team", &SharedInfo::left_team)
      .def_readonly("right_team", &SharedInfo::right_team)
      .def_readonly("left_goals", &SharedInfo::left_goals)
      .def_readonly("right_goals", &SharedInfo::right_goals)
      .def_readonly("is_in_play", &SharedInfo::is_in_play)
      .def_readonly("ball_owned_team", &SharedInfo::ball_owned_team)
      .def_readonly("ball_owned_player", &SharedInfo::ball_owned_player)
      .def_readonly("left_controllers", &SharedInfo::left_controllers)
      .def_readonly("right_controllers", &SharedInfo::right_controllers)
      .def_readonly("game_mode", &SharedInfo::game_mode)
      .def_readonly("step", &SharedInfo::step);

  py::class_<Vector3>(m, "Vector3")
      .def(py::init<float, float, float>(), py::arg("x"), py::arg("y"),
           py::arg("z"))
      .def("__getitem__",
           [](const Vector3& v, int index) {
             return v.GetEnvCoord(CoordIndex(index));
           },
           py::arg("index"))
      .def("__setitem__",
           [](Vector3& v, int index, float value) {
             v.SetEnvCoord(CoordIndex(index), value);
           },
           py::arg("index"), py::arg("value"));

  py::class_<FormationEntry>(m, "FormationEntry")
      .def(py::init<float, float, e_PlayerRole, bool, bool>(), py::arg("x"),
           py::arg("y"), py::arg("role"), py::arg("lazy"),
           py::arg("controllable"))
      .def_readonly("role", &FormationEntry::role)
      .def_property_readonly("position", &FormationEntry::position_env)
      .def_readwrite("lazy", &FormationEntry::lazy)
      .def_readwrite("controllable", &FormationEntry::controllable);
  // push_back() of a std::deque does not move the elements.
  using FormationList = std::deque<FormationEntry>;
  BindObjectList<FormationList>(m, "FormationEntryVec")
      .def("__setitem__",
           [](FormationList& list, py::ssize_t index,
              const FormationEntry& entry) {
             list[ListIndex(index, list.size())] = entry;
           },
           py::arg("index"), py::arg("entry"))
      .def("append",
           [](FormationList& list, const FormationEntry& entry) {
             list.push_back(entry);
           },
           py::arg("entry"))
      .def("extend",
           [](FormationList& list,
              const py::typing::Iterable<FormationEntry>& entries) {
             // Read all entries first: `entries` can be this list.
             std::vector<FormationEntry> added;
             for (py::handle entry : entries) {
               added.push_back(entry.cast<FormationEntry>());
             }
             list.insert(list.end(), added.begin(), added.end());
           },
           py::arg("entries"));

  // GameConfig and ScenarioConfig have no public constructor. Python gets a
  // new object from the static function make().
  py::class_<GameConfig, SHARED_PTR<GameConfig>>(m, "GameConfig")
      .def_static("make", &GameConfig::make)
      .def_readwrite("render", &GameConfig::render)
      .def_readwrite("physics_steps_per_frame",
                     &GameConfig::physics_steps_per_frame)
      .def_readwrite("render_resolution_x", &GameConfig::render_resolution_x)
      .def_readwrite("render_resolution_y", &GameConfig::render_resolution_y);

  py::class_<ScenarioConfig, SHARED_PTR<ScenarioConfig>>(m, "ScenarioConfig")
      .def_static("make", &ScenarioConfig::make)
      .def_readwrite("ball_position", &ScenarioConfig::ball_position)
      .def_readonly("left_team", &ScenarioConfig::left_team)
      .def_readonly("right_team", &ScenarioConfig::right_team)
      .def_readwrite("left_agents", &ScenarioConfig::left_agents)
      .def_readwrite("right_agents", &ScenarioConfig::right_agents)
      .def_readwrite("use_magnet", &ScenarioConfig::use_magnet)
      .def_readwrite("game_engine_random_seed",
                     &ScenarioConfig::game_engine_random_seed)
      .def_readwrite("reverse_team_processing",
                     &ScenarioConfig::reverse_team_processing)
      .def_readwrite("offsides", &ScenarioConfig::offsides)
      .def_readwrite("real_time", &ScenarioConfig::real_time)
      .def_readwrite("left_team_difficulty",
                     &ScenarioConfig::left_team_difficulty)
      .def_readwrite("right_team_difficulty",
                     &ScenarioConfig::right_team_difficulty)
      .def_readwrite("deterministic", &ScenarioConfig::deterministic)
      .def_readwrite("end_episode_on_score",
                     &ScenarioConfig::end_episode_on_score)
      .def_readwrite("end_episode_on_possession_change",
                     &ScenarioConfig::end_episode_on_possession_change)
      .def_readwrite("end_episode_on_out_of_play",
                     &ScenarioConfig::end_episode_on_out_of_play)
      .def_readwrite("game_duration", &ScenarioConfig::game_duration)
      .def_readwrite("second_half", &ScenarioConfig::second_half)
      .def_readwrite("control_all_players",
                     &ScenarioConfig::control_all_players)
      .def_property_readonly("dynamic_player_selection",
                             &ScenarioConfig::DynamicPlayerSelection)
      .def_property_readonly("controllable_left_players",
                             &ScenarioConfig::ControllableLeftPlayers)
      .def_property_readonly("controllable_right_players",
                             &ScenarioConfig::ControllableRightPlayers);

  // The functions that run the simulation or the renderer release the GIL.
  // Other Python threads can then run at the same time.
  py::class_<GameEnv>(m, "GameEnv")
      .def(py::init<>())
      .def("start_game", &GameEnv::start_game)
      .def("get_info", &GameEnv::get_info)
      .def("get_frame",
           [](GameEnv& env) {
             ContextHolder c(&env);
             return py::bytes(env.get_frame());
           })
      .def("perform_action", &GameEnv::action, py::arg("action"),
           py::arg("left_team"), py::arg("player"))
      .def("sticky_action_state", &GameEnv::sticky_action_state,
           py::arg("action"), py::arg("left_team"), py::arg("player"))
      .def("step",
           [](GameEnv& env) {
             ContextHolder c(&env);
             py::gil_scoped_release release;
             env.step();
           })
      // The state and the data that goes with it are byte strings.
      .def("get_state",
           [](GameEnv& env, const py::bytes& to_pickle) {
             return py::bytes(env.get_state(static_cast<std::string>(to_pickle)));
           },
           py::arg("to_pickle"))
      .def("set_state",
           [](GameEnv& env, const py::bytes& state) {
             return py::bytes(env.set_state(static_cast<std::string>(state)));
           },
           py::arg("state"))
      .def("reset",
           [](GameEnv& env, ScenarioConfig& game_config,
              bool init_animation) {
             ContextHolder c(&env);
             env.context->step = -1;
             py::gil_scoped_release release;
             GetTracker()->setDisabled(true);
             env.reset(game_config, init_animation);
             GetTracker()->setDisabled(false);
           },
           py::arg("config"), py::arg("init_animation"))
      .def("render",
           [](GameEnv& env, bool swap_buffer) {
             ContextHolder c(&env);
             py::gil_scoped_release release;
             env.render(swap_buffer);
           },
           py::arg("swap_buffer"))
      // Read-only: an assignment can remove elements of the team lists.
      .def_readonly("config", &GameEnv::scenario_config)
      .def_readwrite("game_config", &GameEnv::game_config)
      .def_readwrite("state", &GameEnv::state)
      .def_readwrite("waiting_for_game_count",
                     &GameEnv::waiting_for_game_count)
      .def("tracker_setup", &GameEnv::tracker_setup, py::arg("start"),
           py::arg("end"));
}
