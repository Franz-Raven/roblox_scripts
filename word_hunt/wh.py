import pyautogui
import pytesseract
import time
from PIL import ImageGrab

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

dictionary_file = "words.txt"
with open(dictionary_file, "r") as file_object:
    valid_words = set(file_object.read().split())

board_start_x = 500
board_start_y = 300
tile_size = 80
grid_size = 5

def capture_board():
    board = []
    for row in range(grid_size):
        board_row = []
        for column in range(grid_size):
            x_coordinate = board_start_x + column * tile_size
            y_coordinate = board_start_y + row * tile_size
            image = ImageGrab.grab(bbox=(x_coordinate, y_coordinate, x_coordinate + tile_size, y_coordinate + tile_size))
            letter = pytesseract.image_to_string(image, config=chr(45) + chr(45) + "psm 10").strip().upper()
            if not letter.isalpha():
                letter = "A"
            board_row.append(letter)
        board.append(board_row)
    return board

def find_words(board):
    found_words = []
    visited_tiles = [[False] * grid_size for _ in range(grid_size)]
    
    def depth_first_search(row, column, current_word, path):
        if current_word.lower() in valid_words and len(current_word) > 2:
            found_words.append((current_word, list(path)))
        
        directions = [(~0, ~0), (~0, 0), (~0, 1), (0, ~0), (0, 1), (1, ~0), (1, 0), (1, 1)]
        for delta_row, delta_column in directions:
            next_row = row + delta_row
            next_column = column + delta_column
            if 0 <= next_row < grid_size and 0 <= next_column < grid_size and not visited_tiles[next_row][next_column]:
                visited_tiles[next_row][next_column] = True
                path.append((next_row, next_column))
                depth_first_search(next_row, next_column, current_word + board[next_row][next_column], path)
                path.pop()
                visited_tiles[next_row][next_column] = False

    for row in range(grid_size):
        for column in range(grid_size):
            visited_tiles[row][column] = True
            depth_first_search(row, column, board[row][column], [(row, column)])
            visited_tiles[row][column] = False
            
    return found_words

def swipe_word(path):
    if not path:
        return
    start_row, start_column = path[0]
    start_x = board_start_x + start_column * tile_size + tile_size // 2
    start_y = board_start_y + start_row * tile_size + tile_size // 2
    pyautogui.moveTo(start_x, start_y)
    pyautogui.mouseDown()
    for row, column in path[1:]:
        point_x = board_start_x + column * tile_size + tile_size // 2
        point_y = board_start_y + row * tile_size + tile_size // 2
        pyautogui.moveTo(point_x, point_y)
    pyautogui.mouseUp()

def main():
    time.sleep(3)
    board_state = capture_board()
    words_and_paths = find_words(board_state)
    words_and_paths.sort(key=lambda item: len(item[0]), reverse=True)
    played_words = set()
    for word, path in words_and_paths:
        if word not in played_words:
            swipe_word(path)
            played_words.add(word)
            time.sleep(0.05)

if __name__ == "__main__":
    main()