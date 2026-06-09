letter = "A" | "B" | "C" | "D" | "E" | "F" | "G" | "H" | "I" | "J" | "K" | "L" | "M" 
       | "N" | "O" | "P" | "Q" | "R" | "S" | "T" | "U" | "V" | "W" | "X" | "Y" | "Z"
       | "a" | "b" | "c" | "d" | "e" | "f" | "g" | "h" | "i" | "j" | "k" | "l" | "m"
       | "n" | "o" | "p" | "q" | "r" | "s" | "t" | "u" | "v" | "w" | "x" | "y" | "z" ;
digit = "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" ;
name_character = letter | digit | "_" ;

number = digit, { digit } ;
identifier = letter, { name_character } ;
parameter = number ;

port_name = ( "I", number ) | "Q" | "QBAR" | "DATA" | "CLK" | "SET" | "CLEAR" ;

signal_name = identifier, [ ".", port_name ] ;

device_type_no_qualifier = "DTYPE" | "XOR" | "RAND" ;
device_type_switch = "SWITCH" ;
device_type_gate = "AND" | "NAND" | "OR" | "NOR" ;
device_type_clock = "CLOCK" ;
device_type_rc = "RC" ;
device_type_siggen = "SIGGEN" ;

device_spec = device_type_no_qualifier
            | ( device_type_switch, "with", "initial", "value", parameter )
            | ( device_type_gate,   "with", parameter, "inputs" )
            | ( device_type_clock,  "with", "period", parameter ) 
            | ( device_type_rc,     "with", "fall", "time", parameter ) 
            | ( device_type_siggen, "with", "sequence", parameter ) ;

device_def = identifier, { ",", identifier },
             ( "is" | "are" ), device_spec, ";" ;
connection_def = signal_name, "to", signal_name, ";";
monitor_def = signal_name, ";" ;

devices = "DEVICES", "{", { device_def }, "}" ;
connections = "CONNECTIONS", "{", { connection_def }, "}" ;
monitors = "MONITORS", "{", { monitor_def }, "}" ;

program = devices, connections, monitors ;