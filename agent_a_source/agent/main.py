"""Main agent orchestrator"""

from datetime import datetime
from pathlib import Path

from agent.core.config import Config
from agent.core.json_utils import save_json
from agent.execution.browser import BrowserExecutor
from agent.thinking.screen_analyzer import generate_screen_task
from agent.thinking.action_planner import infer_action
from agent.thinking.output import ThinkingOutput, console
from agent.vision.omniparser import image_to_base64


class OmniParserAgent:
    """Main web automation agent using OmniParser."""
    
    def __init__(self, url, task, config=None):
        """
        Initialize agent.
        
        Args:
            url: Starting URL
            task: Global task description
            config: Config instance (optional, loads from config.yaml if not provided)
        """
        self.url = url
        self.global_task = task
        self.config = config or Config.from_yaml()
        self.history = []
        
        # Create results directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.results_dir = Path(self.config.automation.results_dir) / timestamp
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize browser executor
        self.browser = BrowserExecutor(self.config, self.results_dir)
        
        ThinkingOutput.section("OMNIPARSER WEB AGENT INITIALIZED")
        console.print(f"[cyan]Global Task:[/cyan] {self.global_task}")
        console.print(f"[cyan]Starting URL:[/cyan] {self.url}")
        console.print(f"[cyan]Max Steps:[/cyan] {self.config.automation.max_steps}")
        console.print(f"[cyan]Results:[/cyan] {self.results_dir}\n")
    
    def run(self):
        """Run the agent."""
        ThinkingOutput.section("STARTING AUTOMATION")
        
        try:
            # Start browser
            self.browser.start(self.url)
            
            # Save initial screenshot
            self.browser.save_screenshot("step_00_initial")
            console.print("[green]✅ Initial screenshot saved[/green]\n")
            
            # Main automation loop
            for step in range(1, self.config.automation.max_steps + 1):
                ThinkingOutput.section(f"STEP {step} - THINKING PROCESS")
                
                # Capture current screen
                image, _ = self.browser.save_screenshot(f"step_{step:02d}_current")
                screenshot_base64 = image_to_base64(image)
                
                # Generate screen task
                ThinkingOutput.step(step, "Analyzing Current Screen")
                console.print(f"[dim]💭 Global Task:[/dim]")
                console.print(f"   {self.global_task}\n")
                
                screen_task_result = generate_screen_task(
                    self.global_task,
                    screenshot_base64,
                    self.history,
                    self.config
                )
                
                # Check if completed or abort
                if screen_task_result.get('completed', False):
                    ThinkingOutput.section("🎉 TASK COMPLETED")
                    console.print(f"[green]Global task has been completed![/green]\n")
                    break
                
                screen_task = screen_task_result.get('screen_task')
                if not screen_task or screen_task == "abort":
                    ThinkingOutput.section("⚠️ AUTOMATION ABORTED")
                    console.print(f"[yellow]Reason:[/yellow] {screen_task_result.get('reasoning', 'Unknown')}\n")
                    break
                
                # Infer action
                ThinkingOutput.step(step, "Inferring Action")
                action_result = infer_action(screen_task, self.config)
                
                action_type = action_result.get('action_type')
                if action_type == "abort":
                    ThinkingOutput.section("⚠️ AUTOMATION ABORTED")
                    console.print(f"[yellow]Reason:[/yellow] {action_result.get('reasoning', 'Unknown')}\n")
                    break
                
                # Execute action
                success, result_message = self.browser.execute_action(
                    action_type=action_type,
                    target=action_result.get('target'),
                    value=action_result.get('value'),
                    step_num=step
                )
                
                # Record in history
                self.history.append({
                    "step": step,
                    "screen_task": screen_task,
                    "action": action_type,
                    "target": action_result.get('target'),
                    "value": action_result.get('value'),
                    "success": success,
                    "result": result_message
                })
                
                # If action failed, continue to next iteration
                if not success:
                    console.print(f"[yellow]⚠️  Action failed, will try different approach in next step[/yellow]\n")
            
            else:
                # Max steps reached
                ThinkingOutput.section("⚠️ MAX STEPS REACHED")
                console.print(f"[yellow]Completed {self.config.automation.max_steps} steps without finishing task[/yellow]\n")
            
            # Save history
            save_json(self.history, self.results_dir / "history.json")
            
            ThinkingOutput.section("AUTOMATION COMPLETE")
            console.print(f"[cyan]Results saved to:[/cyan] {self.results_dir}")
            console.print(f"[cyan]Total steps:[/cyan] {len(self.history)}\n")
            
        except KeyboardInterrupt:
            console.print("\n[yellow]⚠️  Interrupted by user[/yellow]\n")
        
        except Exception as e:
            ThinkingOutput.error(f"Automation failed: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            # Stop browser
            self.browser.stop(auto_close=self.config.automation.auto_close)
