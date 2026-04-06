#!/usr/bin/env python3
"""CLI entry point for OmniParser Web Agent"""

import argparse
import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from agent.main import OmniParserAgent
from agent.core.config import Config
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich import box

console = Console()


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="OmniParser Web Automation Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive mode
  python run_agent.py

  # Direct execution
  python run_agent.py --url google.com --task "search for AI"

  # With custom settings
  python run_agent.py --url naver.com --task "로그인" --max-steps 5 --auto-close

  # Custom config file
  python run_agent.py --config my_config.yaml --url example.com --task "find pricing"
        """
    )

    parser.add_argument('--url', type=str, help='Starting URL')
    parser.add_argument('--task', type=str, help='Task description')
    parser.add_argument('--config', type=str, help='Path to config YAML file')
    parser.add_argument('--browser', type=str, choices=['chromium', 'firefox', 'webkit'], help='Browser type (default: chromium)')
    parser.add_argument('--max-steps', type=int, help='Maximum steps (default: 10)')
    parser.add_argument('--auto-close', action='store_true', help='Auto-close browser when done')
    parser.add_argument('--headless', action='store_true', help='Run browser in headless mode')

    args = parser.parse_args()

    # Load config
    if args.config:
        config = Config.from_yaml(args.config)
    else:
        config = Config.from_yaml()

    # Override config with CLI args
    if args.browser:
        config.browser.browser_type = args.browser
    if args.max_steps:
        config.automation.max_steps = args.max_steps
    if args.auto_close:
        config.automation.auto_close = True
    if args.headless:
        config.browser.headless = True

    # Get URL and task
    url = args.url
    task = args.task

    if not url or not task:
        # Interactive mode with Rich UI
        console.print()
        console.print(
            Panel(
                "[bold cyan]🤖 OMNIPARSER WEB AGENT[/bold cyan]",
                border_style="cyan",
                box=box.DOUBLE
            )
        )
        console.print()

        # Get URL
        if not url:
            url = Prompt.ask("[cyan]🌐 URL[/cyan]").strip()
            if not url:
                console.print("[red]✗ Error: URL is required[/red]")
                sys.exit(1)

        # Get Task
        if not task:
            task = Prompt.ask("[cyan]🎯 Task[/cyan]").strip()
            if not task:
                console.print("[red]✗ Error: Task is required[/red]")
                sys.exit(1)

        # Browser selection (only if not already set via CLI)
        if not args.browser:
            console.print()
            console.print("[bold]Browser Options:[/bold]")

            # Create browser options table
            browser_table = Table(show_header=False, box=None, padding=(0, 2))
            browser_table.add_column("Number", style="cyan")
            browser_table.add_column("Browser", style="white")
            browser_table.add_row("1", "chromium (default)")
            browser_table.add_row("2", "firefox")
            browser_table.add_row("3", "webkit")
            console.print(browser_table)

            browser_choice = Prompt.ask(
                "[cyan]Select browser[/cyan]",
                default="1",
                choices=["1", "2", "3", "chromium", "firefox", "webkit"],
                show_choices=False
            ).strip()

            if browser_choice == '2' or browser_choice.lower() == 'firefox':
                config.browser.browser_type = 'firefox'
            elif browser_choice == '3' or browser_choice.lower() == 'webkit':
                config.browser.browser_type = 'webkit'
            else:
                config.browser.browser_type = 'chromium'

        # Show configuration in a beautiful table
        console.print()
        console.print(
            Panel(
                "[bold yellow]⚙️  CONFIGURATION[/bold yellow]",
                border_style="yellow",
                box=box.ROUNDED
            )
        )

        config_table = Table(show_header=False, box=None, padding=(0, 2))
        config_table.add_column("Setting", style="cyan", width=15)
        config_table.add_column("Value", style="white")
        config_table.add_row("URL", url)
        config_table.add_row("Task", task)
        config_table.add_row("Browser", config.browser.browser_type)
        config_table.add_row("Max Steps", str(config.automation.max_steps))
        config_table.add_row("Auto Close", str(config.automation.auto_close))

        console.print(config_table)
        console.print()

        # Confirm
        if not Confirm.ask("[bold green]Proceed?[/bold green]", default=True):
            console.print("[yellow]⚠️  Aborted.[/yellow]")
            sys.exit(0)
        console.print()

    # Run agent
    agent = OmniParserAgent(url=url, task=task, config=config)
    agent.run()


if __name__ == "__main__":
    main()
