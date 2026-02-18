class Node:
    def __init__(self, key):
        self.key = key
        self.values = []
        self.left = None
        self.right = None

    def __len__(self):
        """
        Return the total number of values in this node and all children.
        """
        left_n = len(self.left) if self.left else 0
        right_n = len(self.right) if self.right else 0
        return len(self.values) + left_n + right_n

    def lookup(self, key):
        """
        Return the values stored for a given key.
        If the key is not in the tree, return [].
        """
        if key == self.key:
            return self.values
        if key < self.key:
            return self.left.lookup(key) if self.left else []
        else:
            return self.right.lookup(key) if self.right else []


class BST:
    def __init__(self):
        self.root = None

    def add(self, key, val):
        """
        Insert a value into the BST at the given key.
        If the key already exists, append val to that node’s values.
        """
        if self.root is None:
            self.root = Node(key)
            self.root.values.append(val)
            return

        cur = self.root
        while True:
            if key == cur.key:
                cur.values.append(val)
                return
            elif key < cur.key:
                if cur.left is None:
                    cur.left = Node(key)
                    cur.left.values.append(val)
                    return
                cur = cur.left
            else:
                if cur.right is None:
                    cur.right = Node(key)
                    cur.right.values.append(val)
                    return
                cur = cur.right

    def __dump(self, node):
        """
        In-order traversal to print (key : values) for each node.
        """
        if node is None:
            return
        self.__dump(node.left)
        print(f"{node.key} : {node.values}")
        self.__dump(node.right)

    def dump(self):
        """
        Print the tree contents in order.
        """
        self.__dump(self.root)

    def __getitem__(self, key):
        """
        Enable bracket lookup (tree[key]) by delegating to root.lookup.
        """
        if self.root is None:
            return []
        return self.root.lookup(key)
