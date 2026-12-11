// AFLA Bridge protocol - RPC method names shared by MCU and Linux.
//
// Keep in sync with app/python/afla/protocol.py and docs/protocol.md.
//
// Direction Linux -> MCU (provided by the sketch, called by Python):
//   afla_command(cmd:int)                 Command enum
//   afla_frame_done(seq:int, phase:int)   frame for (seq, phase) grabbed
//   afla_verdict(seq:int, verdict:int)    Verdict enum
//   afla_heartbeat()                      Linux alive, every <= 1 s
//   afla_status() -> String               "state,fault,seq,run,clean,susp,forced"
//
// Direction MCU -> Linux (notifications, provided by Python):
//   afla_capture(seq:int, phase:int, view:int)  grab the next fresh frame now
//   afla_sorted(seq:int, verdict:int, flags:int)
//   afla_event(event:int, arg:int)        Event enum
#pragma once

#define AFLA_RPC_COMMAND "afla_command"
#define AFLA_RPC_FRAME_DONE "afla_frame_done"
#define AFLA_RPC_VERDICT "afla_verdict"
#define AFLA_RPC_HEARTBEAT "afla_heartbeat"
#define AFLA_RPC_STATUS "afla_status"

#define AFLA_RPC_CAPTURE "afla_capture"
#define AFLA_RPC_SORTED "afla_sorted"
#define AFLA_RPC_EVENT "afla_event"

#define AFLA_PROTOCOL_VERSION 2
