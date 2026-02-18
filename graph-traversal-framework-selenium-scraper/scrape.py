'''
Important!
Enter your full name (as it appears on Canvas) and NetID.  
If you are working in a group (maximum of 4 members), include the full names and NetIDs of all your partners.  
If you're working alone, enter `None` for the partner fields.
'''

'''
Project: MP4
Student 1: Srijan Gupta, sgupta285
Student 2: None, None
Student 3: None, None
Student 4: None, None
'''

from collections import deque
import os
import time
import requests
import pandas as pd
from io import StringIO
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


class GraphSearcher:
    def __init__(self):
        self.visited = set()
        self.order = []

    def visit_and_get_children(self, node):
        raise Exception("must be overridden in sub classes -- don't change me here!")

    def dfs_search(self, node):
        self.visited = set()
        self.order = []
        self.dfs_visit(node)

    def dfs_visit(self, node):
        if node in self.visited:
            return
        self.visited.add(node)
        children = self.visit_and_get_children(node)
        for child in children:
            if child not in self.visited:
                self.dfs_visit(child)

    def bfs_search(self, node):
        self.visited = set()
        self.order = []
        q = deque()
        self.visited.add(node)
        q.append(node)
        while q:
            cur = q.popleft()
            children = self.visit_and_get_children(cur)
            for child in children:
                if child not in self.visited:
                    self.visited.add(child)
                    q.append(child)

class MatrixSearcher(GraphSearcher):
    def __init__(self, df):
        super().__init__()
        self.df = df

    def visit_and_get_children(self, node):
        self.order.append(node)
        row = self.df.loc[node]
        children = [col for col, val in row.items() if int(val) == 1]
        return children


class FileSearcher(GraphSearcher):
    def __init__(self):
        super().__init__()

    def visit_and_get_children(self, node):
        path = os.path.join("file_nodes", node)
        with open(path, "r") as f:
            lines = f.read().splitlines()
        value = lines[0].strip()
        self.order.append(value)
        children_line = lines[1].strip() if len(lines) > 1 else ""
        if children_line == "":
            return []
        children = [tok.strip() for tok in children_line.split(",") if tok.strip()]
        return children

    def concat_order(self):
        return "".join(self.order)


class WebSearcher(GraphSearcher):
    def __init__(self, driver):
        super().__init__()
        self.driver = driver
        self.tables = []

    def visit_and_get_children(self, node):
        self.order.append(node)
        self.driver.get(node)
        try:
            all_tables = pd.read_html(StringIO(self.driver.page_source))
        except ValueError:
            all_tables = []
        expected_cols = {"clue", "latitude", "longitude", "description"}
        for t in all_tables:
            if expected_cols.issubset({str(c) for c in t.columns}):
                t = t[[c for c in ["clue", "latitude", "longitude", "description"] if c in t.columns]]
                self.tables.append(t)
        anchors = self.driver.find_elements(By.TAG_NAME, "a")
        children = []
        for a in anchors:
            href = a.get_attribute("href")
            if href:
                children.append(href)
        return children

    def table(self):
        if not self.tables:
            return pd.DataFrame(columns=["clue", "latitude", "longitude", "description"])
        return pd.concat(self.tables, ignore_index=True)


def get_password(travellog):
    return "".join(str(x) for x in travellog["clue"].tolist())

def _find_first(driver, by, value):
    return driver.find_element(by, value)

def _first_input(driver):
    inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='text']")
    if inputs:
        return inputs[0]
    inputs = driver.find_elements(By.TAG_NAME, "input")
    if inputs:
        return inputs[0]
    raise RuntimeError("No input found for password.")

def _button_with_text(driver, text):
    buttons = driver.find_elements(By.TAG_NAME, "button")
    for b in buttons:
        if (b.text or "").strip().lower() == text.strip().lower():
            return b
    raise RuntimeError(f"Button '{text}' not found.")

def _wait_for_any_img(driver, timeout=10):
    wait = WebDriverWait(driver, timeout)
    return wait.until(EC.presence_of_element_located((By.TAG_NAME, "img")))

def _guess_location_text(driver):
    for by, val in [
        (By.ID, "location"),
        (By.CSS_SELECTOR, "[id*='location']"),
        (By.CSS_SELECTOR, "[class*='location']"),
        (By.TAG_NAME, "h3"),
        (By.TAG_NAME, "p"),
    ]:
        els = driver.find_elements(by, val)
        for e in els:
            txt = (e.text or "").strip()
            if txt:
                return txt
    return ""

def reveal_secrets(driver, url, travellog):
    """
    Automate secret-revealing:
    1. Generate clue/password from BFS travellog
    2. Open main page (url)
    3. Type password and click GO
    4. Click 'View Location'
    5. Save the revealed image to 'Current_Location.jpg'
    6. Return the location text (uppercased for grading)
    """
    password = get_password(travellog)
    driver.get(url)
    inp = _first_input(driver)
    inp.clear()
    inp.send_keys(password)
    go_btn = _button_with_text(driver, "GO")
    go_btn.click()
    try:
        view_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//button[translate(normalize-space(.),'abcdefghijklmnopqrstuvwxyz','ABCDEFGHIJKLMNOPQRSTUVWXYZ')='VIEW LOCATION']"))
        )
    except Exception:
        view_btn = _button_with_text(driver, "View Location")
    view_btn.click()
    img = _wait_for_any_img(driver, timeout=15)
    src = img.get_attribute("src")
    if not src:
        raise RuntimeError("Could not find image src after revealing location.")
    r = requests.get(src, stream=True, timeout=15)
    r.raise_for_status()
    with open("Current_Location.jpg", "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    loc_text = _guess_location_text(driver)
    return (loc_text or "").strip().upper()
