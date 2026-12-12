// Redact user-home prefixes in displayed traces only. Stored execution evidence is unchanged.
export function displayTrace(value:string):string {
  return value.replace(/[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s":]+/gi,'%USERPROFILE%')
    .replace(/\/(?:home|Users)\/[^/\s":]+/g,'%USERPROFILE%');
}
