import glob
import os

def update_tables(pattern, var_name):
    files = glob.glob(pattern, recursive=True)
    for fpath in files:
        with open(fpath, 'r') as f:
            content = f.read()

        if "<th>Location</th>" in content:
            continue

        # Add header right before Status
        content = content.replace("<th>Status</th>", "<th>Location</th>\n                    <th>Status</th>")
        
        # Add data cell right before Status cell. Find the Status line by looking for status}}
        search_str = f"{{{{ {var_name}.status }}}}"
        if search_str in content:
            # We need to insert a td before the td containing the status
            lines = content.split('\n')
            new_lines = []
            for line in lines:
                if search_str in line:
                    indent = len(line) - len(line.lstrip())
                    spaces = " " * indent
                    new_lines.append(f'{spaces}<td>{{{{ {var_name}.location|default:"-" }}}} {{{{ {var_name}.county|default:"" }}}}</td>')
                new_lines.append(line)
            
            with open(fpath, 'w') as f:
                f.write('\n'.join(new_lines))
            print(f"Updated {fpath}")

update_tables('sos/templates/reports/*_report.html', 'emergency')
update_tables('responseTeam/templates/report_generation/*_report.html', 'emergency')
update_tables('responseTeam/templates/dashboard.html', 'incident')
update_tables('responseTeam/templates/*department/*.html', 'incident')
update_tables('sos/templates/history/history.html', 'incident')

