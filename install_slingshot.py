import os


def get_powershell_profile_path():
    profile = os.path.expandvars(r"$PROFILE")
    return os.popen(f'powershell -Command "Write-Output {profile}"').read().strip()


def install_slingshot(python_script_path):
    profile_path = get_powershell_profile_path()

    if not os.path.exists(os.path.dirname(profile_path)):
        os.makedirs(os.path.dirname(profile_path))

    slingshot_function = f"""
function slingshot {{
    param(
        [Parameter(Position=0)]
        [string]$Command
    )
    
    # If no command is provided, run the interactive mode
    if (-not $Command) {{
        # Run the Python script in interactive mode
        python "{python_script_path}" 2>$null

        # Wait for the script to complete successfully
        while ($LASTEXITCODE -ne 0) {{
            Start-Sleep -Seconds 0.2
        }}

        # Check if output file exists
        if (Test-Path "slingshot_output.txt") {{
            # Read the entire file content
            $fileContent = Get-Content -Path "slingshot_output.txt" -Raw
            
            if ([string]::IsNullOrWhiteSpace($fileContent)) {{
                return
            }}

            # Split the content into lines and get the first line as directory
            $lines = @($fileContent -split "`r?`n" | Where-Object {{ $_.Trim() -ne "" }})
            if ($lines.Count -eq 0) {{
                return
            }}
            
            $dir = $lines[0].ToString().Trim()

            # Check if directory exists
            if (Test-Path $dir) {{
                Set-Location $dir
                
                # Check if there are additional lines (for venv activation)
                if ($lines.Count -gt 1) {{
                    for ($i = 1; $i -lt $lines.Count; $i++) {{
                        $venvPath = $lines[$i].Trim()
                                                 if ($venvPath -ne "") {{
                             # Check if the venv path exists
                             if (Test-Path $venvPath) {{
                                 # Activate the virtual environment
                                 $activateScript = Join-Path $venvPath "Scripts\\Activate.ps1"
                                 if (Test-Path $activateScript) {{
                                     & $activateScript
                                 }}
                             }}
                         }}
                    }}
                }}
            }}
            
            # Clean up the output file
            Remove-Item "slingshot_output.txt" -ErrorAction SilentlyContinue
        }}
    }}
    # Handle add command
    elseif ($Command -eq "add") {{
        $currentDir = Get-Location
        $projectName = Split-Path $currentDir -Leaf
        
        # Load the JSON file using Python for all operations
        $jsonPath = "{os.path.dirname(python_script_path)}\\slingshot_projects.json"
        
        # Use Python script to handle JSON operations
        python "{os.path.dirname(python_script_path)}\\add_project.py" $jsonPath $projectName "$($currentDir.Path)" 2>$null
        
        Write-Host "Added project '$projectName' with path: $($currentDir.Path)"
    }}
    else {{
        Write-Host "Unknown command: $Command"
        Write-Host "Usage: slingshot [add]"
        Write-Host "  slingshot - Run interactive project selector"
        Write-Host "  slingshot add - Add current directory to projects"
    }}
}}
""".strip()

    if os.path.exists(profile_path):
        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                if "function slingshot" in f.read():
                    print(
                        "[!] Slingshot function already exists in your PowerShell profile.")
                    return
        except UnicodeDecodeError:
            # Try with different encodings if UTF-8 fails
            try:
                with open(profile_path, "r", encoding="cp1252") as f:
                    if "function slingshot" in f.read():
                        print(
                            "[!] Slingshot function already exists in your PowerShell profile.")
                        return
            except UnicodeDecodeError:
                # If all else fails, assume it doesn't exist and continue
                pass

    with open(profile_path, "a") as f:
        f.write("\n\n# Added by slingshot installer\n")
        f.write(slingshot_function + "\n")

    print(
        f"[✓] Slingshot function added to your PowerShell profile at:\n{profile_path}")
    print("🔁 Restart PowerShell to start using `slingshot`.")


if __name__ == "__main__":
    # absolute directory path of the current script file
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # yay you let me rce kinda sorta technically
    slingshot_py_path = os.path.join(current_dir, "slingshot.py")
    install_slingshot(slingshot_py_path)
