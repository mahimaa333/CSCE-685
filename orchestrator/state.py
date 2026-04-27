from dataclasses import dataclass, field


@dataclass
class ProblemState:
    #Holds all the states for one problem

    # what we're trying to solve
    problem_id: str = ""
    description: str = ""
    entry_point: str = ""
    test_cases: list[str] = field(default_factory=list)

    # where we are right now
    current_code: str | None = None
    iteration: int = 0
    mode: str = "baseline"

    # latest validation results
    result: str = ""
    error_type: str | None = None
    error_message: str | None = None
    traceback: str | None = None
    stdout: str = ""
    stderr: str = ""

    # history across iterations (useful for analysis later)
    error_history: list[str] = field(default_factory=list)
    code_history: list[str] = field(default_factory=list)
    iteration_details: list[dict] = field(default_factory=list)

    # memory module stats
    memory_hits_used: int = 0
    memory_hits_total: list[dict] = field(default_factory=list)

    # final outcome
    final_status: str = ""   # "pass_first_try", "pass_after_reflection", "failed"
    stop_reason: str = ""
    total_iterations: int = 0

    def to_dict(self) -> dict:
        return {
            "problem_id": self.problem_id,
            "description": self.description[:200],
            "entry_point": self.entry_point,
            "mode": self.mode,
            "final_status": self.final_status,
            "total_iterations": self.total_iterations,
            "stop_reason": self.stop_reason,
            "error_history": self.error_history,
            "memory_hits_used": self.memory_hits_used,
            "final_code": self.current_code,
            "iteration_details": self.iteration_details,
        }
