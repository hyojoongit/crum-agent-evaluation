"""Formatted real-time output for transparent thinking process using Rich"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree
from rich.text import Text
from rich import box

# Create a global console instance
console = Console()


class ThinkingOutput:
    """Formatted output for agent thinking process with Rich library."""

    @staticmethod
    def section(title):
        """Print a major section header with colored panel."""
        # Determine color based on title keywords
        if "ERROR" in title or "FAIL" in title or "ABORT" in title:
            style = "bold red"
            border_style = "red"
        elif "COMPLETE" in title or "SUCCESS" in title:
            style = "bold green"
            border_style = "green"
        elif "WARNING" in title:
            style = "bold yellow"
            border_style = "yellow"
        else:
            style = "bold cyan"
            border_style = "cyan"

        console.print()
        console.print(
            Panel(
                Text(title, style=style, justify="center"),
                border_style=border_style,
                box=box.DOUBLE
            )
        )
        console.print()

    @staticmethod
    def step(step_num, title):
        """Print a step header with styled panel."""
        console.print()
        console.print(
            Panel(
                f"[bold blue]Step {step_num}:[/bold blue] {title}",
                border_style="blue",
                box=box.ROUNDED
            )
        )
        console.print()

    @staticmethod
    def thinking(label, content):
        """Print a thinking process item with tree structure."""
        # Create tree with label as root
        tree = Tree(f"[dim]💭 {label}[/dim]")

        # Add content as branches
        if '\n' in str(content):
            for line in str(content).split('\n'):
                if line.strip():
                    tree.add(f"[white]{line.strip()}[/white]")
        else:
            tree.add(f"[white]{content}[/white]")

        console.print(tree)
        console.print()

    @staticmethod
    def action(action_type, target, value=None):
        """Print an action decision with table."""
        # Create table
        table = Table(
            title="⚡ [bold yellow]Action Decision[/bold yellow]",
            box=box.SIMPLE,
            show_header=True,
            header_style="bold yellow"
        )

        table.add_column("Field", style="cyan", width=12)
        table.add_column("Value", style="white")

        table.add_row("Type", action_type)
        table.add_row("Target", str(target))
        if value:
            table.add_row("Value", str(value))

        console.print(table)
        console.print()

    @staticmethod
    def coordinates(x, y, element_id=None, confidence=None):
        """Print coordinates found with formatted table."""
        # Create table
        table = Table(
            title="🎯 [bold magenta]Coordinates Found[/bold magenta]",
            box=box.SIMPLE,
            show_header=True,
            header_style="bold magenta"
        )

        table.add_column("Property", style="cyan", width=15)
        table.add_column("Value", style="white")

        table.add_row("Position", f"({x}, {y})")
        if element_id is not None:
            table.add_row("Element ID", f"[{element_id}]")
        if confidence:
            table.add_row("Confidence", str(confidence))

        console.print(table)
        console.print()

    @staticmethod
    def result(success, message):
        """Print action result with status badge."""
        if success:
            # Green success message
            console.print(f"[bold green]✅ {message}[/bold green]")
        else:
            # Red failure message
            console.print(f"[bold red]❌ {message}[/bold red]")
        console.print()

    @staticmethod
    def error(message):
        """Print error message with red panel."""
        console.print(
            Panel(
                f"[bold red]❌ ERROR[/bold red]\n\n{message}",
                border_style="red",
                box=box.HEAVY
            )
        )
        console.print()
