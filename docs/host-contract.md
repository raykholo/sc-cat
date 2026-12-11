# Agent pointer contract

The behaviour mask in `sc_value(14)` accepts 0..255. Existing bits 1..32 retain their meaning.
Bit 64 makes the cat the agent pointer: supply the agent position as the overlay pointer.
Bit 128 requests the paw tap while clicking (including 0.25 seconds after an agent ui.click).
The paw tracks without lag; reduced motion uses a still sit. Clearing bit 64 lands at the current x before normal behaviour resumes.
Chase supplies the agent position without either new bit, only after human input has been idle for 3 seconds. Human movement, presses, or scrolling restore the human pointer immediately.
