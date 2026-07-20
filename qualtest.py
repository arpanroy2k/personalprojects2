import requests
import curses
from curses import wrapper
from bs4 import BeautifulSoup

def printUnicodeCharacter(DocUrl):
    myresponse = requests.get(DocUrl) # The document is public and google api key is available
    if myresponse.status_code != 200:
        return "Unable to read document"
    reader = BeautifulSoup(myresponse.text, 'html.parser')
    table = reader.find('table')
    if not table:
        return "Table not found inside document"
    tabledata =[]

    rows = table.find_all('tr')

    for row in rows:
        cols = row.find_all('td')
        tabledata.append([elements.text.strip() for elements in cols])
    return tabledata
   
def main(stdscr):
    data = [] 
    url = "https://docs.google.com/document/d/e/2PACX-1vSZ9d7OCd4QMsjJi2VFQmPYLebG2sGqI879_bSPugwOo_fgRcZLAFyfajPWU91UDiLg-RxRD41lVYRA/pub"
    data= printUnicodeCharacter(url)
    numrows = len(data)
    stdscr.clear()

    for i in range (2,numrows):
        row = int(data[i][2])
        col = int(data [i][0])
        char = data[i][1]
        stdscr.addch(row,col,char)

    stdscr.refresh()
    stdscr.getch()
wrapper (main)