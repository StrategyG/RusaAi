from zipfile import ZipFile,ZIP_STORED
with ZipFile('framed.jar') as j, ZipFile('framed8.jar','w') as o:
 for f in j.namelist():
  data=j.read(f)
  if f.startswith(('id/rusaai/', 'org/jsoup/','com/tom_roush/')) and data[7]<52:
   data=data[:7]+bytes([52])+data[8:]
  o.writestr(f,data)
