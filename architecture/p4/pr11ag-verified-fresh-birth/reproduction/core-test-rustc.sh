#!/usr/bin/env bash
set -eu
compiler=$1; shift
case " $* " in
  *" --crate-name proteus_core "*" --test "*|*" --test "*" --crate-name proteus_core "*) exec "$compiler" "$@" --cfg proteus_sqlite_http_fixture ;;
  *) exec "$compiler" "$@" ;;
esac
