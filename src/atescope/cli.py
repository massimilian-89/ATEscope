from pathlib import Path
import pandas as pd
import typer
from .io import load_many
from .analysis import yield_summary, bin_summary, parametric_summary

app = typer.Typer(help="ATEscope: semiconductor ATE data analysis")

@app.command()
def inspect(files: list[Path]):
    data = load_many(files)
    typer.echo(data.info())

@app.command("yield")
def yield_cmd(files: list[Path], by: str = typer.Option(None, "--by")):
    data = load_many(files)
    typer.echo(yield_summary(data, by).to_string(index=False))

@app.command()
def bins(files: list[Path], kind: str = typer.Option("soft", "--kind")):
    data = load_many(files)
    typer.echo(bin_summary(data, kind).to_string(index=False))

@app.command()
def parametric(files: list[Path], test: str = typer.Option(..., "--test"),
               by: str = typer.Option(None, "--by")):
    data = load_many(files)
    typer.echo(parametric_summary(data, test, by).to_string(index=False))

@app.command()
def export(files: list[Path], output: Path = typer.Option(..., "--output", "-o")):
    data = load_many(files)
    output.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output) as writer:
        data.parts.to_excel(writer, sheet_name="Parts", index=False)
        data.measurements.to_excel(writer, sheet_name="Measurements", index=False)
    typer.echo(f"Exported {output}")

if __name__ == "__main__":
    app()
